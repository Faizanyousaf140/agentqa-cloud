"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useDeferredValue, useState } from "react";
import { Button } from "@/components/ui/button";
import { Tag } from "@/components/ui/chip";
import { EmptyState, ErrorBlock, LoadingBlock } from "@/components/ui/feedback";
import { Select, TextInput } from "@/components/ui/form";
import { Pagination } from "@/components/ui/pagination";
import { AnalyzeDialog } from "@/features/requirements/analyze-dialog";
import { RequirementDrawer } from "@/features/requirements/requirement-drawer";
import { requirementKinds, WorkflowStatus } from "@/features/requirements/workflow-status";
import { formatDateTime } from "@/lib/format";
import { isActiveRun, useRequirements, useWorkflowRuns } from "@/lib/queries";
import type { RequirementKind } from "@/lib/types";
import { useProjectId } from "@/lib/use-project-id";

export default function RequirementsPage() {
  const projectId = useProjectId();
  const router = useRouter();
  const selected = Number(useSearchParams().get("requirement"));
  const selectedId = Number.isSafeInteger(selected) && selected > 0 ? selected : null;
  const [kind, setKind] = useState<RequirementKind | "">("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [analyzing, setAnalyzing] = useState(false);
  const deferredSearch = useDeferredValue(search.trim());
  const requirements = useRequirements(projectId, { kind, search: deferredSearch, page });
  const activity = useWorkflowRuns(projectId);
  const runs = activity.data?.results ?? [];
  const recentRuns = runs.filter((run, index) => index < 5 || isActiveRun(run));
  const base = `/projects/${projectId}/requirements`;

  return (
    <div className="space-y-5">
      <title>Requirements</title>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold tracking-tight">Requirements</h2>
          <p className="mt-1 text-sm text-muted">Analyze a document to extract requirements and draft linked test cases.</p>
        </div>
        <Button variant="primary" onClick={() => setAnalyzing(true)}>Analyze document</Button>
      </div>
      <div className="flex flex-wrap gap-3">
        <div className="min-w-48 flex-1">
          <TextInput type="search" aria-label="Search requirements" placeholder="Search title or source quote" value={search} onChange={(event) => {
            setSearch(event.target.value);
            setPage(1);
          }} />
        </div>
        <Select aria-label="Filter by kind" className="w-40" value={kind} onChange={(event) => {
          setKind(event.target.value as RequirementKind | "");
          setPage(1);
        }}>
          <option value="">All kinds</option>
          <option value="functional">Functional</option>
          <option value="non_functional">Non-functional</option>
        </Select>
      </div>
      {requirements.isPending ? <LoadingBlock /> : requirements.error ? (
        <ErrorBlock error={requirements.error} onRetry={() => requirements.refetch()} />
      ) : requirements.data.count === 0 ? (
        <EmptyState title={kind || deferredSearch ? "No matching requirements" : "No extracted requirements"}>
          {kind || deferredSearch ? "Change the search or kind filter." : "Choose a processed document to start analysis."}
        </EmptyState>
      ) : (
        <div className={requirements.isPlaceholderData ? "opacity-60" : undefined}>
          <div className="overflow-x-auto rounded-lg border border-line bg-surface">
            <table aria-label="Extracted requirements" className="w-full text-left text-sm">
              <thead className="border-b border-line bg-canvas/60 text-muted">
                <tr>
                  <th scope="col" className="px-4 py-2.5 font-medium">Requirement</th>
                  <th scope="col" className="hidden px-4 py-2.5 font-medium sm:table-cell">Kind</th>
                  <th scope="col" className="hidden px-4 py-2.5 font-medium md:table-cell">Source</th>
                  <th scope="col" className="px-4 py-2.5 text-right font-medium whitespace-nowrap">Test cases</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {requirements.data.results.map((requirement) => (
                  <tr key={requirement.id} className="hover:bg-canvas/60">
                    <td className="max-w-lg px-4 py-3">
                      <span className="block font-mono text-xs text-muted">{requirement.code}</span>
                      <Link href={`${base}?requirement=${requirement.id}`} scroll={false} replace className="mt-0.5 block font-medium wrap-break-word text-link hover:underline">
                        {requirement.title}
                      </Link>
                      <p className="mt-1 wrap-break-word text-muted md:hidden">{requirement.document_name}</p>
                      <div className="mt-1.5 sm:hidden"><Tag>{requirementKinds[requirement.kind]}</Tag></div>
                    </td>
                    <td className="hidden px-4 py-3 sm:table-cell"><Tag>{requirementKinds[requirement.kind]}</Tag></td>
                    <td className="hidden max-w-52 px-4 py-3 wrap-break-word text-muted md:table-cell">{requirement.document_name}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{requirement.test_case_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} count={requirements.data.count} onPage={setPage} />
        </div>
      )}
      {activity.error && <ErrorBlock title="Could not load workflow activity" error={activity.error} onRetry={() => activity.refetch()} />}
      {recentRuns.length > 0 && (
        <section aria-label="Recent workflow activity" className="rounded-lg border border-line bg-surface">
          <h2 className="border-b border-line px-4 py-3 text-sm font-semibold">Recent workflow activity</h2>
          <ul className="divide-y divide-line" aria-live="polite">
            {recentRuns.map((run) => (
              <li key={run.id} className="flex flex-wrap items-start justify-between gap-x-5 gap-y-2 px-4 py-3">
                <div className="min-w-0">
                  <p className="text-sm font-medium wrap-break-word">
                    {run.kind === "analysis" ? "Analyze document" : "Generate test cases"} · {run.requirement_code ?? run.document_name}
                  </p>
                  <time dateTime={run.created_at} className="text-xs text-muted">{formatDateTime(run.created_at)}</time>
                </div>
                <WorkflowStatus run={run} />
              </li>
            ))}
          </ul>
        </section>
      )}
      {analyzing && <AnalyzeDialog projectId={projectId} runs={runs} onClose={() => setAnalyzing(false)} />}
      {selectedId !== null && (
        <RequirementDrawer key={selectedId} projectId={projectId} id={selectedId} runs={runs} onClose={() => router.replace(base, { scroll: false })} />
      )}
    </div>
  );
}
