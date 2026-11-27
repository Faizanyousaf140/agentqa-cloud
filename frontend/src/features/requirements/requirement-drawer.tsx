"use client";

import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Tag } from "@/components/ui/chip";
import { ErrorBlock, FormError, LoadingBlock } from "@/components/ui/feedback";
import { Drawer } from "@/components/ui/overlay";
import { isActiveRun, useGenerateTestCases, useRequirement } from "@/lib/queries";
import type { WorkflowRun } from "@/lib/types";
import { providerLabels, requirementKinds, WorkflowStatus } from "./workflow-status";

export function RequirementDrawer({ projectId, id, runs, onClose }: {
  projectId: number;
  id: number;
  runs: WorkflowRun[];
  onClose: () => void;
}) {
  const { data: requirement, isPending, error, refetch } = useRequirement(projectId, id);
  const draft = useGenerateTestCases(projectId, id);
  const latestRun = runs.find((run) => run.requirement === id) ?? draft.data;
  const documentBusy = runs.some((run) => run.document === requirement?.document && isActiveRun(run));

  return (
    <Drawer open onClose={onClose} title="Requirement details">
      <header className="flex items-center justify-between gap-4 border-b border-line px-6 py-4">
        <h2 className="text-lg font-semibold">Requirement details</h2>
        <Button size="sm" onClick={onClose}>Close</Button>
      </header>
      {isPending ? <LoadingBlock /> : error ? (
        <div className="p-6"><ErrorBlock error={error} onRetry={() => refetch()} /></div>
      ) : (
        <>
          <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5">
            <div>
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span className="font-mono">{requirement.code}</span>
                <Tag>{requirementKinds[requirement.kind]}</Tag>
                <Tag>{providerLabels[requirement.provider]}</Tag>
              </div>
              <h3 className="mt-2 text-xl leading-snug font-semibold wrap-break-word">{requirement.title}</h3>
            </div>
            <section>
              <h3 className="text-sm font-semibold">Source quote</h3>
              <blockquote className="mt-2 rounded-md border-l-2 border-primary bg-canvas p-3 text-sm leading-relaxed wrap-break-word whitespace-pre-wrap">
                {requirement.source_quote}
              </blockquote>
              <p className="mt-2 text-sm wrap-break-word text-muted">
                {requirement.document_name} · offsets {requirement.char_start}–{requirement.char_end}
              </p>
            </section>
            <section>
              <h3 className="text-sm font-semibold">Acceptance criteria</h3>
              {requirement.acceptance_criteria.length ? (
                <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">
                  {requirement.acceptance_criteria.map((criterion) => <li key={criterion} className="wrap-break-word">{criterion}</li>)}
                </ul>
              ) : <p className="mt-1 text-sm text-muted">No explicit acceptance criteria found.</p>}
            </section>
            {requirement.ambiguities.length > 0 && (
              <section>
                <h3 className="text-sm font-semibold">Open questions</h3>
                <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">
                  {requirement.ambiguities.map((question) => <li key={question} className="wrap-break-word">{question}</li>)}
                </ul>
              </section>
            )}
          </div>
          <footer className="space-y-3 border-t border-line bg-canvas px-6 py-4">
            <FormError error={draft.error} />
            {latestRun && <div aria-live="polite"><WorkflowStatus run={latestRun} /></div>}
            <div className="flex flex-wrap items-center justify-between gap-3">
              {requirement.test_case_count > 0 && (
                <Link href={`/projects/${projectId}/testcases?requirement=${id}`} className="text-sm font-medium text-link hover:underline">
                  View linked test cases ({requirement.test_case_count})
                </Link>
              )}
              <Button
                variant="primary"
                loading={draft.isPending}
                disabled={documentBusy || Boolean(latestRun && isActiveRun(latestRun))}
                onClick={() => draft.mutate()}
              >
                Generate test cases
              </Button>
            </div>
          </footer>
        </>
      )}
    </Drawer>
  );
}
