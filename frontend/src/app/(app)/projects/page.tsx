"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useDeferredValue, useState } from "react";
import { ProjectForm } from "@/features/projects/project-form";
import { PageHeader } from "@/components/shell/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorBlock, LoadingBlock } from "@/components/ui/feedback";
import { TextInput } from "@/components/ui/form";
import { Modal } from "@/components/ui/overlay";
import { Pagination } from "@/components/ui/pagination";
import { formatDate } from "@/lib/format";
import { useCreateProject, useProjects } from "@/lib/queries";

export default function ProjectsPage() {
  const router = useRouter();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const deferredSearch = useDeferredValue(search.trim());

  const { data, error, isPending, isPlaceholderData, refetch } = useProjects({ search: deferredSearch, page });
  const create = useCreateProject();

  return (
    <>
      <title>Projects</title>
      <PageHeader
        title="Projects"
        description="Each project has its own requirement documents and test cases."
        actions={
          <Button variant="primary" onClick={() => setCreating(true)}>
            New project
          </Button>
        }
      />

      <div className="mb-4 max-w-sm">
        <TextInput
          type="search"
          aria-label="Search projects"
          placeholder="Search projects"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
        />
      </div>

      {isPending ? (
        <LoadingBlock />
      ) : error ? (
        <ErrorBlock error={error} onRetry={() => refetch()} />
      ) : data.count === 0 ? (
        deferredSearch ? (
          <EmptyState title="No projects match your search">Try a different name.</EmptyState>
        ) : (
          <EmptyState
            title="Create your first project"
            action={
              <Button variant="primary" onClick={() => setCreating(true)}>
                New project
              </Button>
            }
          >
            Add a project, upload its requirements, then write and review test cases.
          </EmptyState>
        )
      ) : (
        <div className={isPlaceholderData ? "opacity-60" : undefined}>
          <ul className="divide-y divide-line overflow-hidden rounded-lg border border-line bg-surface">
            {data.results.map((p) => (
              <li key={p.id}>
                <Link href={`/projects/${p.id}`} className="grid gap-1 px-5 py-4 hover:bg-canvas md:grid-cols-[1fr_auto] md:items-center md:gap-8">
                  <span className="min-w-0">
                    <span className="block font-medium">{p.name}</span>
                    {p.description && <span className="mt-0.5 block truncate text-sm text-muted">{p.description}</span>}
                  </span>
                  <span className="flex gap-6 text-sm text-muted tabular-nums">
                    <span>{p.document_count} documents</span>
                    <span>{p.test_case_count} test cases</span>
                    <span>Updated {formatDate(p.updated_at)}</span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
          <Pagination page={page} count={data.count} onPage={setPage} />
        </div>
      )}

      <Modal open={creating} onClose={() => setCreating(false)} title="New project">
        <ProjectForm
          submitLabel="Create project"
          onCancel={() => setCreating(false)}
          onSubmit={async (input) => {
            const project = await create.mutateAsync(input);
            setCreating(false);
            router.push(`/projects/${project.id}`);
          }}
        />
      </Modal>
    </>
  );
}
