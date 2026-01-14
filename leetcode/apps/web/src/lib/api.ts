import { z } from "zod";

const ProblemListItemSchema = z.object({
  slug: z.string(),
  title: z.string(),
  difficulty: z.string(),
});

const PaginatedProblemsSchema = z.object({
  total: z.number(),
  page: z.number(),
  limit: z.number(),
  items: z.array(ProblemListItemSchema),
});

const ProblemDetailSchema = z.object({
  slug: z.string(),
  title: z.string(),
  difficulty: z.string(),
  statement_md: z.string(),
  stub: z.string(),
});

const SubmissionSchema = z.object({
  id: z.string().uuid(),
  problem_id: z.string().uuid(),
  language: z.string(),
  code: z.string(),
  status: z.string(),
  verdict: z.string().nullable(),
  runtime_ms: z.number().nullable(),
  stdout: z.string().nullable(),
  stderr: z.string().nullable(),
  attempt_count: z.number(),
  last_error: z.string().nullable(),
  started_at: z.string().datetime().nullable(),
  finished_at: z.string().datetime().nullable(),
  created_at: z.string().datetime(),
});

export type ProblemListItem = z.infer<typeof ProblemListItemSchema>;
export type PaginatedProblems = z.infer<typeof PaginatedProblemsSchema>;
export type ProblemDetail = z.infer<typeof ProblemDetailSchema>;
export type Submission = z.infer<typeof SubmissionSchema>;

const API_PREFIX = "/api";

async function parseJson<T>(response: Response, schema: z.Schema<T>): Promise<T> {
  const raw = await response.json();
  return schema.parse(raw);
}

async function apiFetch<T>(
  path: string,
  schema: z.Schema<T>,
  init: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    cache: "no-store",
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init.headers ?? {}),
    },
  });

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    try {
      const payload = await response.json();
      if (typeof payload?.detail === "string") {
        message = payload.detail;
      }
    } catch {
      // ignore parsing errors
    }
    throw new Error(message);
  }

  return parseJson(response, schema);
}

export async function listProblems(page = 1, limit = 50): Promise<PaginatedProblems> {
  const searchParams = new URLSearchParams({ page: String(page), limit: String(limit) });
  return apiFetch(`/problems?${searchParams.toString()}`, PaginatedProblemsSchema);
}

export async function getProblem(slug: string): Promise<ProblemDetail> {
  const searchParams = new URLSearchParams({ language: "python" });
  return apiFetch(`/problems/${slug}?${searchParams.toString()}`, ProblemDetailSchema);
}

export async function submitSolution(slug: string, code: string): Promise<Submission> {
  return apiFetch(`/problems/${slug}/submit`, SubmissionSchema, {
    method: "POST",
    body: JSON.stringify({ language: "python", code }),
  });
}

export async function getSubmission(id: string): Promise<Submission> {
  return apiFetch(`/submissions/${id}`, SubmissionSchema);
}

