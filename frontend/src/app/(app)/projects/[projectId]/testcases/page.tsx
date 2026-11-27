"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useDeferredValue, useState } from "react";
import { PRIORITY_OPTIONS, TYPE_OPTIONS, typeLabel } from "@/features/testcases/options";
import { TestCaseFormModal } from "@/features/testcases/test-case-form";
import { TestCaseSheet } from "@/features/testcases/test-case-sheet";
import { Button } from "@/components/ui/button";
import { StatusChip, Tag } from "@/components/ui/chip";
import { EmptyState, ErrorBlock, LoadingBlock } from "@/components/ui/feedback";
import { Select, TextInput } from "@/components/ui/form";
import { Pagination } from "@/components/ui/pagination";
import { capitalize } from "@/lib/format";
import { useTestCases } from "@/lib/queries";
import type { Priority, ReviewStatus, TestType } from "@/lib/types";
import { useProjectId } from "@/lib/use-project-id";

export default function TestCasesPage() {
  const projectId = useProjectId();
  const selected = Number(useSearchParams().get("requirement"));
  const requirementId = Number.isSafeInteger(selected) && selected > 0 ? selected : undefined;
  return <TestCasesList key={requirementId ?? "all"} projectId={projectId} requirementId={requirementId} />;
}

function TestCasesList({ projectId, requirementId }: { projectId: number; requirementId?: number }) {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<ReviewStatus | "">("");
  const [testType, setTestType] = useState<TestType | "">("");
  const [priority, setPriority] = useState<Priority | "">("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const [openId, setOpenId] = useState<number | null>(null);
  const deferredSearch = useDeferredValue(search.trim());

  const filtersActive = Boolean(deferredSearch || status || testType || priority || requirementId);
  const { data, error, isPending, isPlaceholderData, refetch } = useTestCases(projectId, {
    search: deferredSearch,
    status,
    test_type: testType,
    priority,
    requirement_id: requirementId,
    page,
  });

  // Any filter change goes back to page 1.
  const onFilter = <T,>(setter: (v: T) => void) => (value: T) => {
    setter(value);
    setPage(1);
  };

  return (
    <div className="space-y-4">
      <title>Test cases</title>
      {requirementId && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
          <Link href={`/projects/${projectId}/requirements?requirement=${requirementId}`} className="font-medium text-link hover:underline">
            View linked requirement
          </Link>
          <Link href={`/projects/${projectId}/testcases`} className="text-muted hover:underline">Show all test cases</Link>
        </div>
      )}
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-48 flex-1">
          <TextInput type="search" aria-label="Search test cases" placeholder="Search title, description, requirement" value={search} onChange={(e) => onFilter(setSearch)(e.target.value)} />
        </div>
        <Select aria-label="Filter by status" className="w-36" value={status} onChange={(e) => onFilter(setStatus)(e.target.value as ReviewStatus | "")}>
          <option value="">All statuses</option>
          <option value="draft">Draft</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
        </Select>
        <Select aria-label="Filter by type" className="w-36" value={testType} onChange={(e) => onFilter(setTestType)(e.target.value as TestType | "")}>
          <option value="">All types</option>
          {TYPE_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </Select>
        <Select aria-label="Filter by priority" className="w-36" value={priority} onChange={(e) => onFilter(setPriority)(e.target.value as Priority | "")}>
          <option value="">All priorities</option>
          {PRIORITY_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </Select>
        <Button variant="primary" onClick={() => setCreating(true)}>
          New test case
        </Button>
      </div>

      {isPending ? (
        <LoadingBlock />
      ) : error ? (
        <ErrorBlock error={error} onRetry={() => refetch()} />
      ) : data.count === 0 ? (
        filtersActive ? (
          <EmptyState title="No test cases match these filters">Clear a filter or change your search.</EmptyState>
        ) : (
          <EmptyState
            title="No test cases yet"
            action={
              <Button variant="primary" onClick={() => setCreating(true)}>
                New test case
              </Button>
            }
          >
            Write a test case by hand or draft cases from a requirement. Each case goes through review.
          </EmptyState>
        )
      ) : (
        <div className={isPlaceholderData ? "opacity-60" : undefined}>
          <div className="overflow-x-auto rounded-lg border border-line bg-surface">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-canvas/60 text-muted">
                <tr>
                  <th className="px-4 py-2.5 font-medium">ID</th>
                  <th className="px-4 py-2.5 font-medium">Title</th>
                  <th className="hidden px-4 py-2.5 font-medium sm:table-cell">Type</th>
                  <th className="hidden px-4 py-2.5 font-medium sm:table-cell">Priority</th>
                  <th className="px-4 py-2.5 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.results.map((tc) => (
                  <tr key={tc.id} className="hover:bg-canvas/60">
                    <td className="px-3 py-3 font-mono whitespace-nowrap sm:px-4">{tc.code}</td>
                    <td className="max-w-md px-4 py-3">
                      <button type="button" onClick={() => setOpenId(tc.id)} className="text-left font-medium text-link hover:underline">
                        {tc.title}
                      </button>
                      {tc.requirement_ref && <p className="mt-0.5 truncate text-muted">{tc.requirement_ref}</p>}
                      <p className="mt-1.5 flex flex-wrap items-center gap-2 text-muted sm:hidden">
                        <Tag>{typeLabel(tc.test_type)}</Tag>
                        <span>{capitalize(tc.priority)} priority</span>
                      </p>
                    </td>
                    <td className="hidden px-4 py-3 sm:table-cell">
                      <Tag>{typeLabel(tc.test_type)}</Tag>
                    </td>
                    <td className="hidden px-4 py-3 sm:table-cell">{capitalize(tc.priority)}</td>
                    <td className="px-4 py-3">
                      <StatusChip status={tc.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} count={data.count} onPage={setPage} />
        </div>
      )}

      <TestCaseFormModal open={creating} onClose={() => setCreating(false)} projectId={projectId} onSaved={(tc) => setOpenId(tc.id)} />
      <TestCaseSheet projectId={projectId} caseId={openId} onClose={() => setOpenId(null)} />
    </div>
  );
}
