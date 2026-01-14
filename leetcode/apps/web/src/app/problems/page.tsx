"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { listProblems } from "@/lib/api";

const difficultyStyles: Record<string, string> = {
  easy: "bg-emerald-100 text-emerald-800",
  medium: "bg-amber-100 text-amber-800",
  hard: "bg-rose-100 text-rose-800",
};

export default function ProblemsPage() {
  const { data, isPending, isError, error } = useQuery({
    queryKey: ["problems"],
    queryFn: () => listProblems(1, 50),
  });

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <p className="text-sm font-medium uppercase tracking-[0.2em] text-muted-foreground">Problems</p>
        <h1 className="text-2xl font-semibold">Choose a challenge</h1>
        <p className="text-muted-foreground">
          Browse available problems from the FastAPI backend. Click into a problem to read the statement and submit a
          solution.
        </p>
      </div>

      {isPending && (
        <div className="grid gap-4 sm:grid-cols-2">
          {Array.from({ length: 4 }).map((_, idx) => (
            <div key={idx} className="h-32 animate-pulse rounded-xl border bg-muted/40" />
          ))}
        </div>
      )}

      {isError && (
        <Card>
          <CardHeader>
            <CardTitle>Failed to load problems</CardTitle>
            <CardDescription>{error instanceof Error ? error.message : "Something went wrong."}</CardDescription>
          </CardHeader>
        </Card>
      )}

      {data && (
        <div className="grid gap-4 sm:grid-cols-2">
          {data.items.map((problem) => {
            const difficultyKey = problem.difficulty.toLowerCase();
            return (
              <Link key={problem.slug} href={`/problems/${problem.slug}`} className="group">
                <Card className="transition duration-150 hover:-translate-y-0.5 hover:border-primary/60 hover:shadow-md">
                  <CardHeader>
                    <CardTitle className="flex items-center justify-between gap-3 text-lg">
                      <span className="line-clamp-2 group-hover:text-primary">{problem.title}</span>
                      <Badge
                        className={difficultyStyles[difficultyKey] ?? "bg-secondary text-secondary-foreground"}
                        variant="secondary"
                      >
                        {problem.difficulty}
                      </Badge>
                    </CardTitle>
                    <CardDescription className="text-xs uppercase tracking-[0.2em] text-muted-foreground">
                      {problem.slug}
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm text-muted-foreground">Open to view the statement and start coding.</p>
                  </CardContent>
                </Card>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}

