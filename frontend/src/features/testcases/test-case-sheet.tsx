"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Chip, StatusChip, Tag } from "@/components/ui/chip";
import { ErrorBlock, FormError, LoadingBlock } from "@/components/ui/feedback";
import { TextArea } from "@/components/ui/form";
import { ConfirmDialog, Drawer } from "@/components/ui/overlay";
import { capitalize, formatDateTime } from "@/lib/format";
import { useDeleteTestCase, useExecutionChecks, useReviewTestCase, useStartExecution, useTestCase } from "@/lib/queries";
import type { TestCase } from "@/lib/types";
import { typeLabel } from "./options";
import { TestCaseFormModal } from "./test-case-form";

interface Props {
  projectId: number;
  caseId: number | null;
  onClose: () => void;
}

export function TestCaseSheet({ projectId, caseId, onClose }: Props) {
  return (
    <Drawer open={caseId !== null} onClose={onClose} title="Test case details">
      {caseId !== null && <SheetBody projectId={projectId} caseId={caseId} onClose={onClose} />}
    </Drawer>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="border-t border-line py-4">
      <h3 className="mb-1.5 text-sm font-semibold">{title}</h3>
      {children}
    </section>
  );
}

function SheetBody({ projectId, caseId, onClose }: { projectId: number; caseId: number; onClose: () => void }) {
  const { data: tc, error, isPending, refetch } = useTestCase(projectId, caseId);
  const { data: checks } = useExecutionChecks();
  const [editing, setEditing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  if (isPending) return <LoadingBlock />;
  if (error) {
    return (
      <div className="p-6">
        <ErrorBlock error={error} onRetry={() => refetch()} />
        <Button className="mt-4" onClick={onClose}>
          Close
        </Button>
      </div>
    );
  }

  return (
    <>
      <header className="flex items-start justify-between gap-4 px-6 pt-5 pb-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-sm font-medium">{tc.code}</span>
            <StatusChip status={tc.status} />
            {tc.source === "ai" && <Chip tone="idle" icon={false}>AI generated</Chip>}
            {tc.source === "rules" && <Chip tone="idle" icon={false}>Rule-based</Chip>}
          </div>
          <h2 className="mt-2 text-xl leading-snug font-semibold">{tc.title}</h2>
        </div>
        <button type="button" onClick={onClose} aria-label="Close" className="rounded p-1 text-muted hover:bg-canvas">
          <svg aria-hidden viewBox="0 0 16 16" className="size-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
            <path d="m4 4 8 8M12 4l-8 8" />
          </svg>
        </button>
      </header>

      <div className="flex-1 overflow-y-auto px-6">
        <dl className="flex flex-wrap gap-x-6 gap-y-2 pb-4 text-sm">
          <div>
            <dt className="text-muted">Type</dt>
            <dd className="mt-0.5">
              <Tag>{typeLabel(tc.test_type)}</Tag>
            </dd>
          </div>
          <div>
            <dt className="text-muted">Priority</dt>
            <dd className="mt-0.5">
              <Tag>{capitalize(tc.priority)}</Tag>
            </dd>
          </div>
          <div>
            <dt className="text-muted">Severity</dt>
            <dd className="mt-0.5">
              <Tag>{capitalize(tc.severity)}</Tag>
            </dd>
          </div>
          <div>
            <dt className="text-muted">Related requirement</dt>
            <dd className="mt-0.5">
              {tc.requirement_id ? (
                <Link href={`/projects/${projectId}/requirements?requirement=${tc.requirement_id}`} className="text-link hover:underline">
                  {tc.requirement_ref}
                </Link>
              ) : tc.requirement_ref || <span className="text-muted">None linked</span>}
            </dd>
          </div>
        </dl>

        {tc.evidence_quote && (
          <Section title="Source evidence for the draft">
            <blockquote className="text-sm leading-relaxed wrap-break-word whitespace-pre-wrap text-muted">{tc.evidence_quote}</blockquote>
          </Section>
        )}

        {tc.execution_check && (
          <Section title="Execution check">
            <p className="text-sm">{checks?.find((check) => check.id === tc.execution_check)?.label ?? tc.execution_check}</p>
          </Section>
        )}

        {tc.description && (
          <Section title="Description">
            <p className="text-sm leading-relaxed whitespace-pre-wrap">{tc.description}</p>
          </Section>
        )}
        {tc.preconditions && (
          <Section title="Preconditions">
            <p className="text-sm leading-relaxed whitespace-pre-wrap">{tc.preconditions}</p>
          </Section>
        )}
        <Section title="Steps">
          <ol className="space-y-2 text-sm">
            {tc.steps.map((step, i) => (
              <li key={i} className="flex gap-3">
                <span aria-hidden className="w-5 shrink-0 text-right font-mono text-muted">
                  {i + 1}.
                </span>
                <span className="leading-relaxed">{step}</span>
              </li>
            ))}
          </ol>
        </Section>
        <Section title="Expected result">
          <p className="text-sm leading-relaxed whitespace-pre-wrap">{tc.expected_result}</p>
        </Section>
        {tc.reviewed_at && (
          <Section title="Last review">
            <p className="text-sm">
              {capitalize(tc.status)} on {formatDateTime(tc.reviewed_at)}
            </p>
            {tc.review_note && <p className="mt-1 text-sm whitespace-pre-wrap text-muted">{tc.review_note}</p>}
          </Section>
        )}
      </div>

      <ReviewBar projectId={projectId} tc={tc} onEdit={() => setEditing(true)} onDelete={() => setConfirmDelete(true)} />

      <TestCaseFormModal open={editing} onClose={() => setEditing(false)} projectId={projectId} existing={tc} />
      <DeleteConfirm projectId={projectId} tc={tc} open={confirmDelete} onClose={() => setConfirmDelete(false)} onDeleted={onClose} />
    </>
  );
}

function ReviewBar({ projectId, tc, onEdit, onDelete }: { projectId: number; tc: TestCase; onEdit: () => void; onDelete: () => void }) {
  const review = useReviewTestCase(projectId);
  const run = useStartExecution(projectId);
  const router = useRouter();
  const [note, setNote] = useState("");

  async function decide(decision: "approve" | "reject") {
    await review.mutateAsync({ id: tc.id, decision, note });
    setNote("");
  }

  return (
    <footer className="space-y-3 border-t border-line bg-canvas/50 px-6 py-4">
      <FormError error={review.error} />
      <FormError error={run.error} />
      <label className="block text-sm font-medium" htmlFor="review-note">
        Review note (optional)
      </label>
      <TextArea id="review-note" rows={2} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Why are you approving or rejecting this test case?" />
      <div className="flex flex-wrap items-center gap-2">
        {tc.status === "approved" && tc.execution_check && (
          <Button variant="primary" loading={run.isPending} onClick={() => run.mutate(tc.id, {
            onSuccess: (execution) => router.push(`/projects/${projectId}/executions?run=${execution.id}`),
          })}>Run approved check</Button>
        )}
        {tc.status !== "approved" && (
          <Button variant="primary" loading={review.isPending && review.variables?.decision === "approve"} disabled={review.isPending} onClick={() => decide("approve")}>
            Approve
          </Button>
        )}
        {tc.status !== "rejected" && (
          <Button loading={review.isPending && review.variables?.decision === "reject"} disabled={review.isPending} onClick={() => decide("reject")}>
            Reject
          </Button>
        )}
        <span className="ml-auto flex gap-2">
          <Button variant="ghost" onClick={onEdit}>
            Edit
          </Button>
          <Button variant="ghost" onClick={onDelete}>
            Delete
          </Button>
        </span>
      </div>
    </footer>
  );
}

function DeleteConfirm({ projectId, tc, open, onClose, onDeleted }: { projectId: number; tc: TestCase; open: boolean; onClose: () => void; onDeleted: () => void }) {
  const remove = useDeleteTestCase(projectId);
  return (
    <ConfirmDialog
      open={open}
      onClose={onClose}
      title="Delete this test case?"
      message={`${tc.code} "${tc.title}" will be deleted permanently. Its number will not be reused.`}
      confirmLabel="Delete test case"
      loading={remove.isPending}
      error={<FormError error={remove.error} />}
      onConfirm={async () => {
        await remove.mutateAsync(tc.id);
        onClose();
        onDeleted();
      }}
    />
  );
}
