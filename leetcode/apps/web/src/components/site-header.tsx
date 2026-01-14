import Link from "next/link";
import { Button } from "@/components/ui/button";

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-20 border-b bg-background/80 backdrop-blur supports-[backdrop-filter]:bg-background/60">
      <div className="mx-auto flex h-14 w-full max-w-6xl items-center justify-between px-4">
        <Link href="/problems" className="flex items-center gap-2 font-semibold">
          <div className="rounded-md bg-primary px-2 py-1 text-sm text-primary-foreground">LeetCode</div>
          <span className="text-sm text-muted-foreground">Workbench</span>
        </Link>
        <nav className="flex items-center gap-2">
          <Button asChild variant="ghost" size="sm" className="font-medium">
            <Link href="/problems">Problems</Link>
          </Button>
        </nav>
      </div>
    </header>
  );
}

