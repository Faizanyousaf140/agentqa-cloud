"use client";

import { useRef, useState, type DragEvent } from "react";
import { cx } from "@/lib/cx";
import { errorMessage } from "@/components/ui/feedback";
import { useUploadDocument } from "@/lib/queries";

const ACCEPT = ".pdf,.txt,.md,.markdown";

export function UploadZone({ projectId }: { projectId: number }) {
  const upload = useUploadDocument(projectId);
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failures, setFailures] = useState<Array<{ name: string; message: string }>>([]);

  async function uploadAll(files: File[]) {
    if (files.length === 0) return;
    setBusy(true);
    setFailures([]);
    const failed: Array<{ name: string; message: string }> = [];
    for (const file of files) {
      try {
        await upload.mutateAsync(file); // one at a time: the API rate-limits uploads
      } catch (err) {
        failed.push({ name: file.name, message: errorMessage(err) });
      }
    }
    setFailures(failed);
    setBusy(false);
    if (inputRef.current) inputRef.current.value = "";
  }

  function onDrop(e: DragEvent) {
    e.preventDefault();
    setDragging(false);
    void uploadAll(Array.from(e.dataTransfer.files));
  }

  return (
    <div>
      <label
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={cx(
          "flex cursor-pointer flex-col items-center rounded-lg border-2 border-dashed px-6 py-8 text-center focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-link",
          dragging ? "border-link bg-link/5" : "border-line bg-surface hover:bg-canvas",
        )}
      >
        <span className="font-medium">{busy ? "Uploading…" : "Drop files here or choose files"}</span>
        <span className="mt-1 text-sm text-muted">PDF, Markdown or plain text. Up to 10 MB each.</span>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept={ACCEPT}
          disabled={busy}
          aria-label="Upload requirement documents"
          className="sr-only"
          onChange={(e) => void uploadAll(Array.from(e.target.files ?? []))}
        />
      </label>
      {failures.length > 0 && (
        <ul role="alert" className="mt-3 space-y-1 rounded-md bg-bad-bg px-4 py-3 text-sm text-bad">
          {failures.map((f) => (
            <li key={f.name}>
              <span className="font-medium">{f.name}:</span> {f.message}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
