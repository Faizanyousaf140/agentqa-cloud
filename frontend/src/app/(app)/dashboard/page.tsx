"use client";

import Link from "next/link";
import { PageHeader, Panel } from "@/components/shell/page-header";
import { CountRows, StackedBar } from "@/components/stats";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorBlock, LoadingBlock } from "@/components/ui/feedback";
import { formatDate } from "@/lib/format";
import { useDashboard } from "@/lib/queries";

export default function DashboardPage() {
  const { data, error, isPending, refetch } = useDashboard();

  return (
    <>
      <title>Dashboard</title>
      <PageHeader title="Dashboard" description="Where your projects and test cases stand right now." />
      {isPending ? (
        <LoadingBlock />
      ) : error ? (
        <ErrorBlock error={error} onRetry={() => refetch()} />
      ) : data.totals.projects === 0 ? (
        <EmptyState
          title="No projects yet"
          action={
            <Link href="/projects">
              <Button variant="primary">Create your first project</Button>
            </Link>
          }
        >
          A project holds your requirement documents and the test cases written for them.
        </EmptyState>
      ) : (
        <div className="space-y-5">
          <Panel>
            <dl className="grid grid-cols-3 divide-x divide-line text-center">
              {[
                ["Projects", data.totals.projects],
                ["Test cases", data.totals.test_cases],
                ["Documents", data.totals.documents],
              ].map(([label, value]) => (
                <div key={label} className="px-2">
                  <dd className="text-3xl font-semibold tabular-nums">{value}</dd>
                  <dt className="mt-1 text-sm text-muted">{label}</dt>
                </div>
              ))}
            </dl>
          </Panel>

          <div className="grid gap-5 md:grid-cols-3">
            <Panel title="Test case review">
              <StackedBar counts={data.test_cases_by_status} />
              <div className="mt-4">
                <CountRows counts={data.test_cases_by_status} />
              </div>
            </Panel>
            <Panel title="Test case types">
              <CountRows counts={data.test_cases_by_type} />
            </Panel>
            <Panel title="Document processing">
              <StackedBar counts={data.documents_by_status} />
              <div className="mt-4">
                <CountRows counts={data.documents_by_status} highlight={["failed"]} />
              </div>
            </Panel>
          </div>

          <Panel title="Recently updated projects">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-muted">
                  <tr>
                    <th className="pb-2 font-medium">Project</th>
                    <th className="pb-2 font-medium">Documents</th>
                    <th className="pb-2 font-medium">Test cases</th>
                    <th className="pb-2 font-medium">Approved</th>
                    <th className="pb-2 font-medium">Updated</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {data.recent_projects.map((p) => (
                    <tr key={p.id}>
                      <td className="py-2.5 pr-4">
                        <Link href={`/projects/${p.id}`} className="font-medium text-link hover:underline">
                          {p.name}
                        </Link>
                      </td>
                      <td className="py-2.5 tabular-nums">{p.document_count}</td>
                      <td className="py-2.5 tabular-nums">{p.test_case_count}</td>
                      <td className="py-2.5 tabular-nums">
                        {p.approved_count} of {p.test_case_count}
                      </td>
                      <td className="py-2.5 text-muted">{formatDate(p.updated_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          <div className="grid gap-5 md:grid-cols-2">
            <Panel title="Execution results">
              <CountRows counts={data.executions_by_status} highlight={["failed", "error"]} />
            </Panel>
            <Panel title="Recent failures">
              {data.recent_failures.length ? (
                <ul className="space-y-2 text-sm">
                  {data.recent_failures.map((run) => (
                    <li key={run.id}>
                      <Link href={`/projects/${run.project_id}/executions?run=${run.id}`} className="font-medium wrap-break-word text-link hover:underline">
                        {run.case_code} · {run.case_title}
                      </Link>
                      {run.finished_at && <p className="text-muted">{formatDate(run.finished_at)}</p>}
                    </li>
                  ))}
                </ul>
              ) : <p className="text-sm text-muted">No failed checks.</p>}
            </Panel>
          </div>
        </div>
      )}
    </>
  );
}
