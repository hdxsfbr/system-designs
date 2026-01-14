import json
import logging
import shutil
import subprocess
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
import uuid
import uvicorn
from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from redis import Redis
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker
from .db import get_session_factory
from .models import Problem, Submission
from .redis_client import (
    CONSUMER_NAME,
    GROUP_NAME,
    STREAM_NAME,
    DLQ_STREAM_NAME,
    check_redis,
    ensure_consumer_group,
    get_redis_client,
)
from .settings import get_settings

MAX_ATTEMPTS = 3
STALE_AFTER = timedelta(minutes=2)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("runner.main")


def run_submission_in_sandbox(problem: Problem, submission: Submission, tmp_dir: Path) -> dict[str, Any]:
    user_code_path = tmp_dir / "user_code.py"
    spec_path = tmp_dir / "spec.json"
    run_path = tmp_dir / "run.py"

    user_code_path.write_text(submission.code)
    spec_path.write_text(json.dumps(problem.judge_spec or {}))
    run_path.write_text(
        "\n".join(
            [
                "import importlib",
                "import json",
                "import time",
                "import traceback",
                "from contextlib import redirect_stdout, redirect_stderr",
                "from io import StringIO",
                "",
                "def truncate(val, max_len=500):",
                "    text = json.dumps(val, default=str)",
                "    return (text[:max_len] + '...') if len(text) > max_len else text",
                "",
                "def main():",
                "    result = {'verdict': 'AC', 'stdout': '', 'stderr': '', 'runtime_ms': 0}",
                "    start = time.perf_counter()",
                "    buf_out, buf_err = StringIO(), StringIO()",
                "    try:",
                "        with open('spec.json') as f:",
                "            spec = json.load(f)",
                "        entrypoint = spec.get('entrypoint', 'solve')",
                "        tests = spec.get('tests', [])",
                "        mod = importlib.import_module('user_code')",
                "        func = getattr(mod, entrypoint)",
                "        with redirect_stdout(buf_out), redirect_stderr(buf_err):",
                "            for idx, test in enumerate(tests):",
                "                args = test.get('input', [])",
                "                expected = test.get('output')",
                "                actual = func(*args)",
                "                if actual != expected:",
                "                    result['verdict'] = 'WA'",
                "                    result['stderr'] = json.dumps({",
                "                        'failing_test_index': idx,",
                "                        'expected': truncate(expected),",
                "                        'got': truncate(actual),",
                "                        'input': truncate(args),",
                "                    })",
                "                    break",
                "    except Exception:",
                "        result['verdict'] = 'RE'",
                "        buf_err.write(traceback.format_exc())",
                "    if not result.get('stderr'):",
                "        result['stderr'] = buf_err.getvalue()",
                "    result['stdout'] = buf_out.getvalue()",
                "    result['runtime_ms'] = int((time.perf_counter() - start) * 1000)",
                "    print(json.dumps(result))",
                "",
                "if __name__ == '__main__':",
                "    main()",
            ]
        )
    )

    docker_bin = None
    for candidate in [shutil.which("docker"), "/usr/bin/docker", "/usr/bin/docker.io", "/usr/local/bin/docker"]:
        if candidate and Path(candidate).exists():
            docker_bin = candidate
            break
    cmd = [
        docker_bin,
        "run",
        "--rm",
        "--network",
        "none",
        "--cpus",
        "1",
        "--memory",
        "256m",
        "--pids-limit",
        "128",
        "--read-only",
        "--cap-drop",
        "ALL",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=64m",
        "-e",
        "PYTHONDONTWRITEBYTECODE=1",
        "-v",
        f"{tmp_dir}:/workspace:ro",
        "-w",
        "/workspace",
        "python:3.12-slim",
        "python",
        "run.py",
    ]

    if docker_bin is None:
        raise RuntimeError("docker binary not found in runner container")

    try:
        completed = subprocess.run(cmd, capture_output=True, text=True, timeout=2)
    except subprocess.TimeoutExpired:
        return {"verdict": "TLE", "stdout": "", "stderr": "time limit exceeded", "runtime_ms": 2000}

    stdout = completed.stdout.strip()
    stderr = completed.stderr.strip()

    if not stdout:
        return {
            "verdict": "RE",
            "stdout": stdout,
            "stderr": stderr or "no output from sandbox",
            "runtime_ms": None,
        }

    if completed.returncode != 0 and not stdout:
        raise RuntimeError(stderr or "sandbox process failed without output")

    try:
        parsed = json.loads(stdout.splitlines()[-1])
        if "stdout" not in parsed:
            parsed["stdout"] = stdout
        if "stderr" not in parsed:
            parsed["stderr"] = stderr
        return parsed
    except json.JSONDecodeError:
        return {"verdict": "RE", "stdout": stdout, "stderr": stderr or "invalid JSON from sandbox", "runtime_ms": None}


def process_message(
    redis_client: Redis,
    session_factory: sessionmaker,
    message_id: str,
    payload: dict[str, Any],
) -> None:
    submission_id_raw = payload.get("submission_id")
    if not submission_id_raw:
        logger.warning("Received message %s without submission_id", message_id)
        redis_client.xack(STREAM_NAME, GROUP_NAME, message_id)
        return

    try:
        submission_uuid = uuid.UUID(submission_id_raw)
    except ValueError:
        logger.warning("Invalid submission_id '%s' in message %s", submission_id_raw, message_id)
        redis_client.xack(STREAM_NAME, GROUP_NAME, message_id)
        return

    session: Session = session_factory()
    try:
        submission = session.get(Submission, submission_uuid)
        if submission is None:
            logger.warning("Submission %s not found; acknowledging message %s", submission_uuid, message_id)
            redis_client.xack(STREAM_NAME, GROUP_NAME, message_id)
            return

        now = datetime.now(timezone.utc)

        if (submission.attempt_count or 0) >= MAX_ATTEMPTS and submission.status != "done":
            submission.status = "done"
            submission.verdict = submission.verdict or "RE"
            submission.finished_at = now
            submission.last_error = submission.last_error or "max attempts reached"
            session.commit()
            redis_client.xadd(
                DLQ_STREAM_NAME,
                {
                    "submission_id": str(submission.id),
                    "reason": "max_attempts",
                    "attempt_count": submission.attempt_count or 0,
                },
            )
            redis_client.xack(STREAM_NAME, GROUP_NAME, message_id)
            logger.warning("Submission %s reached max attempts; sent to DLQ", submission_uuid)
            return

        if submission.status == "running" and submission.started_at and submission.started_at < now - STALE_AFTER:
            submission.status = "queued"
            submission.started_at = None
            submission.last_error = "stale run detected; requeued"
            session.commit()

        if submission.status == "done":
            logger.info("Submission %s already done; acknowledging message %s", submission_uuid, message_id)
            redis_client.xack(STREAM_NAME, GROUP_NAME, message_id)
            return

        problem = session.execute(
            select(Problem).where(Problem.id == submission.problem_id)
        ).scalar_one_or_none()
        if problem is None or not problem.judge_spec:
            submission.status = "done"
            submission.verdict = "RE"
            submission.stderr = "Missing judge specification"
            submission.finished_at = now
            submission.last_error = "missing judge_spec"
            session.commit()
            redis_client.xadd(
                DLQ_STREAM_NAME,
                {"submission_id": str(submission.id), "reason": "missing_judge_spec", "attempt_count": submission.attempt_count or 0},
            )
            redis_client.xack(STREAM_NAME, GROUP_NAME, message_id)
            logger.warning("Missing judge_spec for submission %s", submission_uuid)
            return

        submission.status = "running"
        submission.started_at = now
        submission.finished_at = None
        submission.attempt_count = (submission.attempt_count or 0) + 1
        submission.last_error = None
        session.commit()

        try:
            with tempfile.TemporaryDirectory() as tmp_dir:
                result = run_submission_in_sandbox(problem, submission, Path(tmp_dir))

            submission.status = "done"
            submission.verdict = result.get("verdict")
            submission.runtime_ms = result.get("runtime_ms")
            submission.stdout = result.get("stdout")
            submission.stderr = result.get("stderr")
            submission.finished_at = datetime.now(timezone.utc)
            session.commit()
            logger.info("Processed submission %s verdict=%s", submission_uuid, submission.verdict)
            if submission.last_error or submission.verdict == "RE":
                redis_client.xadd(
                    DLQ_STREAM_NAME,
                    {
                        "submission_id": str(submission.id),
                        "reason": submission.last_error or submission.stderr or "runtime_error",
                        "attempt_count": submission.attempt_count or 0,
                    },
                )
            redis_client.xack(STREAM_NAME, GROUP_NAME, message_id)
        except Exception as exc:
            session.rollback()
            submission = session.get(Submission, submission_uuid)
            if submission is None:
                redis_client.xack(STREAM_NAME, GROUP_NAME, message_id)
                return

            submission.last_error = str(exc)
            if (submission.attempt_count or 0) < MAX_ATTEMPTS:
                submission.status = "queued"
                submission.started_at = None
                submission.finished_at = None
                session.commit()
                redis_client.xadd(STREAM_NAME, {"submission_id": str(submission.id)})
                redis_client.xack(STREAM_NAME, GROUP_NAME, message_id)
                logger.exception("Retrying submission %s after error", submission_uuid)
            else:
                submission.status = "done"
                submission.verdict = "RE"
                submission.finished_at = datetime.now(timezone.utc)
                submission.stderr = (submission.stderr or "") + f"\n{submission.last_error}"
                session.commit()
                redis_client.xadd(
                    DLQ_STREAM_NAME,
                    {
                        "submission_id": str(submission.id),
                        "reason": submission.last_error,
                        "attempt_count": submission.attempt_count or 0,
                    },
                )
                redis_client.xack(STREAM_NAME, GROUP_NAME, message_id)
                logger.exception("Max attempts reached for submission %s", submission_uuid)
    finally:
        session.close()


def worker_loop(stop_event: threading.Event, consumer_name: str) -> None:
    redis_client = get_redis_client()
    session_factory = get_session_factory()
    while not stop_event.is_set():
        try:
            messages = redis_client.xreadgroup(
                groupname=GROUP_NAME,
                consumername=consumer_name,
                streams={STREAM_NAME: ">"},
                count=1,
                block=5000,
            )
            if not messages:
                continue

            for _, entries in messages:
                for message_id, fields in entries:
                    process_message(redis_client, session_factory, message_id, fields)
        except Exception:
            logger.exception("Worker loop error [consumer=%s]", consumer_name)
            time.sleep(1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("runner started")
    redis_ok = await run_in_threadpool(check_redis)
    logger.info("Startup Redis connectivity: %s", redis_ok)
    ensure_consumer_group()
    settings = get_settings()
    stop_event = threading.Event()
    threads: list[threading.Thread] = []
    for idx in range(max(1, settings.runner_concurrency)):
        consumer_name = f"{settings.runner_id}-{CONSUMER_NAME}-{idx+1}"
        thread = threading.Thread(target=worker_loop, args=(stop_event, consumer_name), daemon=True)
        thread.start()
        threads.append(thread)
    app.state.worker_stop_event = stop_event
    app.state.worker_threads = threads
    yield
    stop_event.set()
    for thread in threads:
        thread.join(timeout=5)


app = FastAPI(lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


def main() -> None:
    uvicorn.run("app.main:app", host="0.0.0.0", port=8001, reload=False)


if __name__ == "__main__":
    main()
