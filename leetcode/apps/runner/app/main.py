import json
import logging
import shutil
import subprocess
import tempfile
import threading
import time
from contextlib import asynccontextmanager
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
    check_redis,
    ensure_consumer_group,
    get_redis_client,
)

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
                "            for test in tests:",
                "                args = test.get('input', [])",
                "                expected = test.get('output')",
                "                actual = func(*args)",
                "                if actual != expected:",
                "                    result['verdict'] = 'WA'",
                "                    break",
                "    except Exception:",
                "        result['verdict'] = 'RE'",
                "        buf_err.write(traceback.format_exc())",
                "    result['stdout'] = buf_out.getvalue()",
                "    result['stderr'] = buf_err.getvalue()",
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
        return {
            "verdict": "RE",
            "stdout": "",
            "stderr": "docker binary not found in runner container",
            "runtime_ms": None,
        }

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
    redis_client: Redis, session_factory: sessionmaker, message_id: str, payload: dict[str, Any]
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

    session: Session
    session = session_factory()
    try:
        submission = session.get(Submission, submission_uuid)
        if submission is None:
            logger.warning("Submission %s not found; acknowledging message %s", submission_uuid, message_id)
            redis_client.xack(STREAM_NAME, GROUP_NAME, message_id)
            return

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
            session.commit()
            redis_client.xack(STREAM_NAME, GROUP_NAME, message_id)
            logger.warning("Missing judge_spec for submission %s", submission_uuid)
            return

        submission.status = "running"
        session.commit()

        with tempfile.TemporaryDirectory() as tmp_dir:
            result = run_submission_in_sandbox(problem, submission, Path(tmp_dir))

        submission.status = "done"
        submission.verdict = result.get("verdict")
        submission.runtime_ms = result.get("runtime_ms")
        submission.stdout = result.get("stdout")
        submission.stderr = result.get("stderr")
        session.commit()
        logger.info("Processed submission %s verdict=%s", submission_uuid, submission.verdict)
    except Exception:
        logger.exception("Failed processing submission %s", submission_id_raw)
    finally:
        redis_client.xack(STREAM_NAME, GROUP_NAME, message_id)
        session.close()


def worker_loop(stop_event: threading.Event) -> None:
    redis_client = get_redis_client()
    session_factory = get_session_factory()
    while not stop_event.is_set():
        try:
            messages = redis_client.xreadgroup(
                groupname=GROUP_NAME,
                consumername=CONSUMER_NAME,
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
            logger.exception("Worker loop error")
            time.sleep(1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("runner started")
    redis_ok = await run_in_threadpool(check_redis)
    logger.info("Startup Redis connectivity: %s", redis_ok)
    ensure_consumer_group()
    stop_event = threading.Event()
    worker_thread = threading.Thread(target=worker_loop, args=(stop_event,), daemon=True)
    worker_thread.start()
    app.state.worker_stop_event = stop_event
    app.state.worker_thread = worker_thread
    yield
    stop_event.set()
    worker_thread.join(timeout=5)


app = FastAPI(lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


def main() -> None:
    uvicorn.run("app.main:app", host="0.0.0.0", port=8001, reload=False)


if __name__ == "__main__":
    main()
