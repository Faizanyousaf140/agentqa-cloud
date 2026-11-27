"use client";

import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ErrorBlock, FormError, LoadingBlock } from "@/components/ui/feedback";
import { Modal } from "@/components/ui/overlay";
import { Pagination } from "@/components/ui/pagination";
import { isActiveRun, useAnalyzeDocument, useDocuments } from "@/lib/queries";
import type { WorkflowRun } from "@/lib/types";

export function AnalyzeDialog({ projectId, runs, onClose }: { projectId: number; runs: WorkflowRun[]; onClose: () => void }) {
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<number | null>(null);
  const docs = useDocuments(projectId, { status: "processed", page });
  const analysis = useAnalyzeDocument(projectId);
  const activeDocs = new Set(runs.filter(isActiveRun).map((run) => run.document));

  return (
    <Modal open onClose={onClose} title="Analyze document" wide>
      <FormError error={analysis.error} />
      {docs.isPending ? <LoadingBlock /> : docs.error ? (
        <ErrorBlock error={docs.error} onRetry={() => docs.refetch()} />
      ) : docs.data.count === 0 ? (
        <p className="text-sm text-muted">
          Upload a requirements document and wait for its text to be processed. <Link href={`/projects/${projectId}/documents`} className="text-link hover:underline">Go to documents</Link>
        </p>
      ) : (
        <>
          <ul className="divide-y divide-line">
            {docs.data.results.map((doc) => (
              <li key={doc.id} className="flex items-center justify-between gap-4 py-3 first:pt-0">
                <span className="min-w-0 text-sm font-medium wrap-break-word">{doc.original_filename}</span>
                <Button
                  size="sm"
                  disabled={activeDocs.has(doc.id) || analysis.isPending || docs.isPlaceholderData}
                  loading={analysis.isPending && selected === doc.id}
                  aria-label={`Analyze ${doc.original_filename}`}
                  onClick={() => {
                    setSelected(doc.id);
                    analysis.mutate(doc.id, { onSuccess: onClose });
                  }}
                >
                  {activeDocs.has(doc.id) ? "In progress" : "Analyze"}
                </Button>
              </li>
            ))}
          </ul>
          <Pagination page={page} count={docs.data.count} onPage={setPage} />
        </>
      )}
    </Modal>
  );
}
