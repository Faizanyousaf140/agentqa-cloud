"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { StatusChip } from "@/components/ui/chip";
import { EmptyState, ErrorBlock, LoadingBlock } from "@/components/ui/feedback";
import { Select } from "@/components/ui/form";
import { Drawer } from "@/components/ui/overlay";
import { Pagination } from "@/components/ui/pagination";
import { capitalize, formatDateTime } from "@/lib/format";
import { useExecution, useExecutions } from "@/lib/queries";
import type { ExecutionStatus } from "@/lib/types";
import { useProjectId } from "@/lib/use-project-id";

const statuses: ExecutionStatus[] = ["queued", "running", "passed", "failed", "skipped", "error"];
const duration = (ms: number | null) => ms === null ? "—" : `${(ms / 1000).toFixed(2)} s`;

export default function ExecutionsPage() {
  const projectId = useProjectId();
  const router = useRouter();
  const runId = useSearchParams().get("run");
  const [status, setStatus] = useState<ExecutionStatus | "">("");
  const [page, setPage] = useState(1);
  const runs = useExecutions(projectId, { status, page });
  const base = `/projects/${projectId}/executions`;

  return (
    <div className="space-y-4">
      <title>Executions</title>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-semibold tracking-tight">Executions</h2>
        <Select aria-label="Filter by execution status" className="w-40" value={status} onChange={(event) => {
          setStatus(event.target.value as ExecutionStatus | "");
          setPage(1);
        }}>
          <option value="">All statuses</option>
          {statuses.map((value) => <option key={value} value={value}>{capitalize(value)}</option>)}
        </Select>
      </div>
      {runs.isPending ? <LoadingBlock /> : runs.error ? (
        <ErrorBlock error={runs.error} onRetry={() => runs.refetch()} />
      ) : runs.data.count === 0 ? (
        <EmptyState title={status ? "No matching executions" : "No executions yet"}>
          {status ? "Choose another status." : "Choose a bundled check on a test case, approve the case, and run the check."}
        </EmptyState>
      ) : (
        <>
          <div className="overflow-x-auto rounded-lg border border-line bg-surface">
            <table className="w-full text-left text-sm" aria-label="Execution history">
              <thead className="border-b border-line bg-canvas/60 text-muted">
                <tr>
                  <th scope="col" className="px-4 py-2.5 font-medium">Test case</th>
                  <th scope="col" className="hidden px-4 py-2.5 font-medium sm:table-cell">Framework</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">Status</th>
                  <th scope="col" className="hidden px-4 py-2.5 font-medium md:table-cell">Created</th>
                  <th scope="col" className="hidden px-4 py-2.5 font-medium md:table-cell">Duration</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {runs.data.results.map((run) => (
                  <tr key={run.id}>
                    <td className="max-w-md px-4 py-3">
                      <Link href={`${base}?run=${run.id}`} replace scroll={false} className="font-medium wrap-break-word text-link hover:underline">
                        {run.case_code} · {run.case_title}
                      </Link>
                      <p className="mt-0.5 wrap-break-word text-muted">{run.check_label}</p>
                    </td>
                    <td className="hidden px-4 py-3 sm:table-cell">{run.framework}</td>
                    <td className="px-4 py-3"><StatusChip status={run.status} /></td>
                    <td className="hidden px-4 py-3 whitespace-nowrap md:table-cell">{formatDateTime(run.created_at)}</td>
                    <td className="hidden px-4 py-3 whitespace-nowrap tabular-nums md:table-cell">{duration(run.duration_ms)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} count={runs.data.count} onPage={setPage} />
        </>
      )}
      {runId && /^[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}$/i.test(runId) && (
        <ExecutionDrawer key={runId} projectId={projectId} id={runId} onClose={() => router.replace(base, { scroll: false })} />
      )}
    </div>
  );
}

function ExecutionDrawer({ projectId, id, onClose }: { projectId: number; id: string; onClose: () => void }) {
  const { data, error, isPending, refetch } = useExecution(projectId, id);
  const failure = data?.failure_analysis;
  return (
    <Drawer open onClose={onClose} title="Execution details">
      <header className="flex justify-between gap-4 border-b border-line px-6 py-4">
        <h2 className="text-lg font-semibold">Execution details</h2>
        <Button size="sm" onClick={onClose}>Close</Button>
      </header>
      {isPending ? <LoadingBlock /> : error ? (
        <div className="p-6"><ErrorBlock error={error} onRetry={() => refetch()} /></div>
      ) : (
        <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5">
          <div>
            <div className="flex flex-wrap items-center gap-2 text-sm" aria-live="polite">
              <span className="font-mono">{data.case_code}</span>
              <StatusChip status={data.status} />
              <span className="text-muted">{data.framework} · {duration(data.duration_ms)}</span>
            </div>
            <h3 className="mt-2 text-xl font-semibold wrap-break-word">{data.case_title}</h3>
            <p className="mt-1 text-sm text-muted">{data.check_label} · {formatDateTime(data.created_at)}</p>
          </div>
          {failure?.category && (
            <section className="space-y-2 rounded-lg border border-line bg-canvas p-4 text-sm">
              <h3 className="font-semibold">Failure analysis</h3>
              <p className="text-muted">{capitalize(failure.category.replaceAll("_", " "))} · {failure.provider === "rules" ? "Rule-based" : failure.provider}</p>
              {failure.evidence && <blockquote className="border-l-2 border-line pl-3 font-mono text-xs wrap-break-word">{failure.evidence}</blockquote>}
              <p><strong>Hypothesis</strong> {failure.hypothesis}</p>
              <p><strong>Suggested next step</strong> {failure.next_step}</p>
            </section>
          )}
          {data.logs && (
            <section>
              <h3 className="mb-2 text-sm font-semibold">Runner logs</h3>
              <pre className="max-h-72 overflow-auto rounded-md border border-line bg-canvas p-3 text-xs wrap-break-word whitespace-pre-wrap">{data.logs}</pre>
            </section>
          )}
          {data.screenshot && (
            <section>
              <h3 className="mb-2 text-sm font-semibold">Browser screenshot</h3>
              <Image src={`data:image/png;base64,${data.screenshot}`} alt="Demo checkout captured during the check" width={800} height={500} unoptimized className="h-auto w-full rounded-lg border border-line" />
            </section>
          )}
        </div>
      )}
    </Drawer>
  );
}
