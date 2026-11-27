"use client";

import { useState } from "react";
import { SearchPanel } from "@/features/documents/search-panel";
import { UploadZone } from "@/features/documents/upload-zone";
import { Button } from "@/components/ui/button";
import { StatusChip, Tag } from "@/components/ui/chip";
import { EmptyState, ErrorBlock, LoadingBlock, errorMessage } from "@/components/ui/feedback";
import { Select } from "@/components/ui/form";
import { ConfirmDialog, Modal } from "@/components/ui/overlay";
import { Pagination } from "@/components/ui/pagination";
import { formatBytes, formatDateTime } from "@/lib/format";
import { useDeleteDocument, useDocuments, useDocumentText, useReindexDocument } from "@/lib/queries";
import type { DocumentStatus, ProjectDocument } from "@/lib/types";
import { useProjectId } from "@/lib/use-project-id";

const MAX_SHOWN_CHARS = 50_000;

function TextViewer({ projectId, doc, onClose }: { projectId: number; doc: ProjectDocument | null; onClose: () => void }) {
  const { data, error, isPending } = useDocumentText(projectId, doc?.id ?? null);
  const text = data?.extracted_text ?? "";
  return (
    <Modal open={doc !== null} onClose={onClose} title={doc?.original_filename ?? "Document"} wide>
      {isPending ? (
        <LoadingBlock />
      ) : error ? (
        <p className="text-bad">{errorMessage(error)}</p>
      ) : (
        <>
          <pre className="max-h-[60dvh] overflow-auto rounded-md bg-canvas p-4 text-sm leading-relaxed whitespace-pre-wrap">{text.slice(0, MAX_SHOWN_CHARS)}</pre>
          {text.length > MAX_SHOWN_CHARS && <p className="mt-2 text-sm text-muted">Showing the first {MAX_SHOWN_CHARS.toLocaleString()} of {text.length.toLocaleString()} characters.</p>}
        </>
      )}
    </Modal>
  );
}

export default function DocumentsPage() {
  const projectId = useProjectId();
  const [status, setStatus] = useState<DocumentStatus | "">("");
  const [page, setPage] = useState(1);
  const [viewing, setViewing] = useState<ProjectDocument | null>(null);
  const [deleting, setDeleting] = useState<ProjectDocument | null>(null);

  const { data, error, isPending, isPlaceholderData, refetch } = useDocuments(projectId, { status, page });
  const remove = useDeleteDocument(projectId);
  const reindex = useReindexDocument(projectId);

  return (
    <div className="space-y-5">
      <title>Documents</title>
      <UploadZone projectId={projectId} />
      <SearchPanel projectId={projectId} />

      <div className="flex items-center gap-3">
        <label htmlFor="doc-status" className="text-sm font-medium">
          Status
        </label>
        <Select
          id="doc-status"
          className="w-44"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value as DocumentStatus | "");
            setPage(1);
          }}
        >
          <option value="">All</option>
          <option value="processed">Processed</option>
          <option value="failed">Failed</option>
          <option value="processing">Processing</option>
          <option value="pending">Pending</option>
        </Select>
      </div>

      {isPending ? (
        <LoadingBlock />
      ) : error ? (
        <ErrorBlock error={error} onRetry={() => refetch()} />
      ) : data.count === 0 ? (
        <EmptyState title={status ? "No documents with this status" : "No documents yet"}>
          {status ? "Choose a different status to see other documents." : "Upload requirements or specifications. Their text is extracted so test cases can reference them."}
        </EmptyState>
      ) : (
        <div className={isPlaceholderData ? "opacity-60" : undefined}>
          <div className="overflow-x-auto rounded-lg border border-line bg-surface">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-canvas/60 text-muted">
                <tr>
                  <th className="px-4 py-2.5 font-medium">File</th>
                  <th className="px-4 py-2.5 font-medium">Type</th>
                  <th className="px-4 py-2.5 font-medium">Size</th>
                  <th className="px-4 py-2.5 font-medium">Status</th>
                  <th className="px-4 py-2.5 font-medium">Search index</th>
                  <th className="px-4 py-2.5 font-medium">Uploaded</th>
                  <th className="px-4 py-2.5">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.results.map((doc) => (
                  <tr key={doc.id} className="align-top">
                    <td className="max-w-xs px-4 py-3">
                      <p className="truncate font-medium">{doc.original_filename}</p>
                      {doc.status === "failed" && <p className="mt-0.5 text-bad">{doc.error_message}</p>}
                    </td>
                    <td className="px-4 py-3">
                      <Tag>{doc.file_type.toUpperCase()}</Tag>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap tabular-nums">{formatBytes(doc.size_bytes)}</td>
                    <td className="px-4 py-3">
                      <StatusChip status={doc.status} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusChip status={doc.index_status} />
                      {doc.index_status === "indexed" && <p className="mt-0.5 text-muted tabular-nums">{doc.chunk_count} {doc.chunk_count === 1 ? "passage" : "passages"}</p>}
                      {doc.index_status === "failed" && (
                        <>
                          <p className="mt-0.5 text-bad">{doc.index_error}</p>
                          <Button size="sm" className="mt-1" loading={reindex.isPending && reindex.variables === doc.id} onClick={() => reindex.mutate(doc.id)}>
                            Retry indexing
                          </Button>
                        </>
                      )}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-muted">{formatDateTime(doc.created_at)}</td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end gap-1 whitespace-nowrap">
                        {doc.status === "processed" && (
                          <Button size="sm" variant="ghost" onClick={() => setViewing(doc)}>
                            View text
                          </Button>
                        )}
                        <Button size="sm" variant="ghost" onClick={() => setDeleting(doc)} aria-label={`Delete ${doc.original_filename}`}>
                          Delete
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} count={data.count} onPage={setPage} />
        </div>
      )}

      <TextViewer projectId={projectId} doc={viewing} onClose={() => setViewing(null)} />
      <ConfirmDialog
        open={deleting !== null}
        onClose={() => setDeleting(null)}
        title="Delete this document?"
        message={`"${deleting?.original_filename ?? ""}" and its extracted text will be deleted permanently.`}
        confirmLabel="Delete document"
        loading={remove.isPending}
        error={remove.error && <p className="text-bad">{errorMessage(remove.error)}</p>}
        onConfirm={async () => {
          if (!deleting) return;
          await remove.mutateAsync(deleting.id);
          setDeleting(null);
        }}
      />
    </div>
  );
}
