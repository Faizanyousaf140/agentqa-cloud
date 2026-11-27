"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { ErrorBlock, LoadingBlock } from "@/components/ui/feedback";
import { ApiError } from "@/lib/api";
import { cx } from "@/lib/cx";
import { useProject } from "@/lib/queries";
import { useProjectId } from "@/lib/use-project-id";

export function ProjectShell({ children }: { children: ReactNode }) {
  const id = useProjectId();
  const pathname = usePathname();
  const { data: project, error, isPending, refetch } = useProject(id);

  if (isPending) return <LoadingBlock label="Loading project" />;

  if (error) {
    if (error instanceof ApiError && error.status === 404) {
      return (
        <div className="py-16 text-center">
          <p className="text-lg font-medium">Project not found</p>
          <p className="mt-1 text-sm text-muted">It may have been deleted, or it belongs to another account.</p>
          <Link href="/projects">
            <Button className="mt-4">Back to projects</Button>
          </Link>
        </div>
      );
    }
    return <ErrorBlock error={error} onRetry={() => refetch()} />;
  }

  const base = `/projects/${id}`;
  const tabs = [
    { href: base, label: "Overview", count: null },
    { href: `${base}/documents`, label: "Documents", count: project.document_count },
    { href: `${base}/requirements`, label: "Requirements", count: null },
    { href: `${base}/testcases`, label: "Test cases", count: project.test_case_count },
    { href: `${base}/executions`, label: "Executions", count: null },
  ];

  return (
    <>
      <nav aria-label="Breadcrumb" className="mb-2 text-sm text-muted">
        <Link href="/projects" className="hover:underline">
          Projects
        </Link>
      </nav>
      <h1 className="text-2xl font-semibold tracking-tight">{project.name}</h1>
      {project.base_url && (
        <a href={project.base_url} target="_blank" rel="noopener noreferrer" className="mt-1 inline-block text-sm text-link hover:underline">
          {project.base_url}
        </a>
      )}
      <div role="tablist" aria-label="Project sections" className="mt-5 mb-6 flex flex-wrap gap-1 border-b border-line">
        {tabs.map((tab) => {
          const active = pathname === tab.href;
          return (
            <Link
              key={tab.href}
              href={tab.href}
              role="tab"
              aria-selected={active}
              className={cx(
                "-mb-px border-b-2 px-2 py-2.5 text-sm font-medium whitespace-nowrap sm:px-3",
                active ? "border-primary text-ink" : "border-transparent text-muted hover:text-ink",
              )}
            >
              {tab.label}
              {tab.count !== null && <span className="ml-1.5 text-xs text-muted tabular-nums">{tab.count}</span>}
            </Link>
          );
        })}
      </div>
      {children}
    </>
  );
}
