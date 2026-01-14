"use client";

import dynamic from "next/dynamic";
import { use, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import ReactMarkdown from "react-markdown";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { getProblem, getSubmission, submitSolution, type ProblemDetail } from "@/lib/api";

const MonacoEditor = dynamic(() => import("@monaco-editor/react"), {
  ssr: false,
  loading: () => (
    <div className="flex h-64 items-center justify-center rounded-xl border bg-muted/50 text-sm text-muted-foreground">
      Loading editor...
    </div>
  ),
});

const difficultyTone: Record<string, string> = {
  easy: "bg-emerald-100 text-emerald-800",
  medium: "bg-amber-100 text-amber-800",
  hard: "bg-rose-100 text-rose-800",
};

const verdictLabels: Record<string, string> = {
  AC: "Accepted",
  WA: "Wrong Answer",
  RE: "Runtime Error",
  TLE: "Time Limit Exceeded",
};

function parseFailureDetails(stderr: string | null) {
  if (!stderr) return null;
  try {
    const parsed = JSON.parse(stderr);
    if (parsed && typeof parsed === "object" && ("expected" in parsed || "got" in parsed)) {
      return parsed as { expected?: string; got?: string; failing_test_index?: number; input?: string };
    }
  } catch {
    return null;
  }
  return null;
}

function ProblemWorkspace({ problem }: { problem: ProblemDetail }) {
  const [code, setCode] = useState(() => problem.stub);
  const [submissionId, setSubmissionId] = useState<string | null>(null);

  const submitMutation = useMutation({
    mutationFn: (payload: { code: string }) => submitSolution(problem.slug, payload.code),
    onSuccess: (submission) => {
      setSubmissionId(submission.id);
    },
  });

  const submissionQuery = useQuery({
    queryKey: ["submission", submissionId],
    queryFn: () => getSubmission(submissionId as string),
    enabled: Boolean(submissionId),
    refetchInterval: (query) => (query.state.data?.status === "done" ? false : 1000),
  });

  const difficultyClass =
    difficultyTone[problem.difficulty.toLowerCase()] ?? "bg-secondary text-secondary-foreground";

  return (
    <>
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-3xl font-semibold leading-tight">{problem.title}</h1>
          <Badge className={difficultyClass} variant="secondary">
            {problem.difficulty}
          </Badge>
          <Badge variant="outline" className="text-muted-foreground">
            {problem.slug}
          </Badge>
        </div>
        <p className="text-muted-foreground">
          Solve the problem below using Python. Submit to run against the judge and track the verdict in real time.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Problem statement</CardTitle>
          <CardDescription>The markdown comes directly from the FastAPI backend.</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="markdown">
            <ReactMarkdown>{problem.statement_md}</ReactMarkdown>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Solution</CardTitle>
          <CardDescription>Use the provided stub to get started. Only Python is supported for now.</CardDescription>
          <CardAction>
            <Button onClick={() => submitMutation.mutate({ code })} disabled={submitMutation.isPending}>
              {submitMutation.isPending ? "Submitting..." : "Submit solution"}
            </Button>
          </CardAction>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <div className="text-sm text-muted-foreground">Language: Python</div>
          <div className="overflow-hidden rounded-xl border">
            <MonacoEditor
              height="420px"
              defaultLanguage="python"
              theme="vs-dark"
              value={code}
              options={{
                minimap: { enabled: false },
                fontSize: 14,
              }}
              onChange={(val) => setCode(val ?? "")}
            />
          </div>
          {submitMutation.isError && (
            <p className="text-sm text-destructive">
              {submitMutation.error instanceof Error
                ? submitMutation.error.message
                : "Failed to submit. Please try again."}
            </p>
          )}
          {submissionId && (
            <div className="rounded-lg border bg-muted/50 px-4 py-3 text-sm">
              <p className="font-medium">Submission ID</p>
              <p className="text-muted-foreground">{submissionId}</p>
              <p className="text-muted-foreground">
                Status: {submissionQuery.data?.status ?? "queued"} {submissionQuery.isFetching && "(checking...)"}
              </p>
              {submissionQuery.isError && (
                <p className="text-destructive">
                  {submissionQuery.error instanceof Error
                    ? submissionQuery.error.message
                    : "Unable to poll submission right now."}
                </p>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {submissionQuery.data && (
        <Card>
          <CardHeader>
            <CardTitle>Verdict</CardTitle>
            <CardDescription>
              {submissionQuery.data.status === "done"
                ? "Execution finished. See details below."
                : "Running... polling every second."}
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4">
            <div className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
              <div>
                <p className="text-muted-foreground">Verdict</p>
                <p className="font-medium">
                  {verdictLabels[submissionQuery.data.verdict ?? ""] ?? submissionQuery.data.verdict ?? "Pending"}
                </p>
              </div>
              <div>
                <p className="text-muted-foreground">Runtime (ms)</p>
                <p className="font-medium">{submissionQuery.data.runtime_ms ?? "—"}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Status</p>
                <p className="font-medium capitalize">{submissionQuery.data.status}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Attempts</p>
                <p className="font-medium">{submissionQuery.data.attempt_count}</p>
              </div>
            </div>

            {parseFailureDetails(submissionQuery.data.stderr) && (
              <div className="grid gap-2 rounded-lg border bg-secondary/40 p-4 text-sm">
                <p className="font-semibold text-foreground">Failing test details</p>
                {(() => {
                  const details = parseFailureDetails(submissionQuery.data.stderr);
                  if (!details) return null;
                  return (
                    <div className="grid gap-2">
                      {"failing_test_index" in details && details.failing_test_index !== undefined && (
                        <div className="grid gap-1">
                          <p className="text-muted-foreground">Test index</p>
                          <p className="font-medium">{details.failing_test_index}</p>
                        </div>
                      )}
                      {"input" in details && details.input !== undefined && (
                        <div className="grid gap-1">
                          <p className="text-muted-foreground">Input</p>
                          <p className="font-medium break-words">{details.input}</p>
                        </div>
                      )}
                      {"expected" in details && details.expected !== undefined && (
                        <div className="grid gap-1">
                          <p className="text-muted-foreground">Expected</p>
                          <p className="font-medium break-words">{details.expected}</p>
                        </div>
                      )}
                      {"got" in details && details.got !== undefined && (
                        <div className="grid gap-1">
                          <p className="text-muted-foreground">Got</p>
                          <p className="font-medium break-words">{details.got}</p>
                        </div>
                      )}
                    </div>
                  );
                })()}
              </div>
            )}

            <div className="grid gap-3">
              <p className="text-sm font-medium text-muted-foreground">Stdout</p>
              <pre className="whitespace-pre-wrap rounded-lg bg-secondary/50 p-3 text-sm">
                {submissionQuery.data.stdout ?? "(empty)"}
              </pre>
            </div>

            <div className="grid gap-3">
              <p className="text-sm font-medium text-muted-foreground">Stderr</p>
              <pre className="whitespace-pre-wrap rounded-lg bg-secondary/50 p-3 text-sm">
                {submissionQuery.data.stderr ?? "(empty)"}
              </pre>
            </div>
          </CardContent>
        </Card>
      )}
    </>
  );
}

export default function ProblemDetailPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = use(params);
  const {
    data: problem,
    isPending: problemLoading,
    isError: problemError,
    error: problemErrorValue,
  } = useQuery({
    queryKey: ["problem", slug],
    queryFn: () => getProblem(slug),
  });

  return (
    <div className="flex flex-col gap-6">
      {problemLoading && <div className="h-32 animate-pulse rounded-xl border bg-muted/40" />}

      {problemError && (
        <Card>
          <CardHeader>
            <CardTitle>Unable to load problem</CardTitle>
            <CardDescription>
              {problemErrorValue instanceof Error ? problemErrorValue.message : "Something went wrong."}
            </CardDescription>
          </CardHeader>
        </Card>
      )}

      {problem && <ProblemWorkspace key={problem.slug} problem={problem} />}
    </div>
  );
}
