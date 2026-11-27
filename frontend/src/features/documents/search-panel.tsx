"use client";

import { useState, type FormEvent } from "react";
import { Panel } from "@/components/shell/page-header";
import { Button } from "@/components/ui/button";
import { FormError } from "@/components/ui/feedback";
import { TextInput } from "@/components/ui/form";
import { useSearch } from "@/lib/queries";
import type { SearchHit } from "@/lib/types";

function Passage({ hit }: { hit: SearchHit }) {
  const truncated = hit.char_end - hit.char_start > hit.excerpt.length;
  return (
    <li className="rounded-lg border border-line p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <p className="font-medium">{hit.document_name}</p>
        <p className="text-sm text-muted">
          Passage {hit.chunk_index + 1}, characters {hit.char_start.toLocaleString()} to {hit.char_end.toLocaleString()}
        </p>
      </div>
      <p className="mt-2 text-sm leading-relaxed whitespace-pre-wrap">
        {hit.excerpt}
        {truncated && "…"}
      </p>
      <p className="mt-2 text-xs text-muted">Relevance {hit.score.toFixed(2)}</p>
    </li>
  );
}

export function SearchPanel({ projectId }: { projectId: number }) {
  const search = useSearch(projectId);
  const [query, setQuery] = useState("");
  const [asked, setAsked] = useState("");

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    const text = query.trim();
    if (!text) return;
    setAsked(text);
    search.mutate(text);
  }

  const data = search.data;
  const lexical = data?.embedding_model.startsWith("hashing");

  return (
    <Panel title="Search your requirements">
      <form onSubmit={onSubmit} className="flex flex-wrap gap-2" role="search">
        <div className="min-w-60 flex-1">
          <TextInput
            aria-label="Search question"
            placeholder="For example: what happens after failed login attempts?"
            maxLength={500}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <Button type="submit" variant="primary" loading={search.isPending} disabled={!query.trim()}>
          Search
        </Button>
      </form>
      <p className="mt-2 text-sm text-muted">Finds the passages in this project&apos;s processed documents. Nothing leaves your project.</p>

      <div className="mt-4" aria-live="polite">
        <FormError error={search.error} />
        {data && !search.isPending && (
          <>
            {data.results.length === 0 ? (
              <p className="rounded-md bg-canvas px-4 py-3 text-sm">
                No passages match &ldquo;{asked}&rdquo;. Try words that appear in your requirements, or upload more documents.
              </p>
            ) : (
              <>
                <p className="mb-3 text-sm text-muted">
                  {data.results.length} {data.results.length === 1 ? "passage" : "passages"} for &ldquo;{asked}&rdquo;, best match first.
                </p>
                <ul className="space-y-3">
                  {data.results.map((hit) => (
                    <Passage key={hit.chunk_id} hit={hit} />
                  ))}
                </ul>
              </>
            )}
            {lexical && (
              <p className="mt-3 text-sm text-muted">
                This search matches shared words, not meaning. A question worded very differently from the document may not find it.
              </p>
            )}
          </>
        )}
      </div>
    </Panel>
  );
}
