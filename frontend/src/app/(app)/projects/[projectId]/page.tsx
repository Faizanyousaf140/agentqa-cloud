"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ProjectForm } from "@/features/projects/project-form";
import { Panel } from "@/components/shell/page-header";
import { CountRows, StackedBar } from "@/components/stats";
import { Button } from "@/components/ui/button";
import { ErrorBlock, LoadingBlock, errorMessage } from "@/components/ui/feedback";
import { ConfirmDialog } from "@/components/ui/overlay";
import { useDeleteProject, useProject, useProjectSummary, useUpdateProject } from "@/lib/queries";
import { useProjectId } from "@/lib/use-project-id";

export default function ProjectOverviewPage() {
  const id = useProjectId();
  const router = useRouter();
  const { data: project } = useProject(id);
  const { data: summary, error, isPending, refetch } = useProjectSummary(id);
  const update = useUpdateProject(id);
  const remove = useDeleteProject();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [saved, setSaved] = useState(false);

  if (isPending) return <LoadingBlock />;
  if (error) return <ErrorBlock error={error} onRetry={() => refetch()} />;

  const { test_cases: cases, documents } = summary;

  return (
    <div className="space-y-5">
      <title>{summary.project.name}</title>
      <div className="grid gap-5 md:grid-cols-3">
        <Panel title={`Test case review (${cases.total})`}>
          <StackedBar counts={cases.by_status} />
          <div className="mt-4">
            <CountRows counts={cases.by_status} />
          </div>
        </Panel>
        <Panel title="By type">
          <CountRows counts={cases.by_type} />
        </Panel>
        <Panel title="By priority">
          <CountRows counts={cases.by_priority} />
        </Panel>
      </div>
      <Panel title={`Documents (${documents.total})`}>
        <div className="max-w-sm">
          <CountRows counts={documents.by_status} highlight={["failed"]} />
        </div>
      </Panel>

      <div className="grid gap-5 md:grid-cols-2">
        <Panel title="Execution results">
          <CountRows counts={summary.executions} highlight={["failed", "error"]} />
        </Panel>
        <Panel title="Requirements linked to test cases">
          <p className="text-2xl font-semibold tabular-nums">{summary.requirement_coverage.linked} of {summary.requirement_coverage.total}</p>
          <p className="mt-1 text-sm text-muted">Count of extracted requirements with at least one linked test case.</p>
        </Panel>
      </div>

      {project && (
        <Panel title="Project settings">
          <div className="max-w-xl">
            <ProjectForm
              key={project.updated_at}
              initial={project}
              submitLabel="Save changes"
              onSubmit={async (input) => {
                setSaved(false);
                await update.mutateAsync(input);
                setSaved(true);
              }}
            />
            {saved && (
              <p role="status" className="mt-3 text-sm text-ok">
                Changes saved.
              </p>
            )}
          </div>
        </Panel>
      )}

      <Panel title="Delete project" className="border-bad/30">
        <p className="max-w-xl text-sm text-muted">Deleting a project permanently removes its documents and test cases. This cannot be undone.</p>
        <Button variant="danger" className="mt-3" onClick={() => setConfirmDelete(true)}>
          Delete project
        </Button>
      </Panel>

      <ConfirmDialog
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        title="Delete this project?"
        message={`"${summary.project.name}", its ${documents.total} documents and ${cases.total} test cases will be deleted permanently.`}
        confirmLabel="Delete project"
        loading={remove.isPending}
        error={remove.error && <p className="text-bad">{errorMessage(remove.error)}</p>}
        onConfirm={async () => {
          await remove.mutateAsync(id);
          router.replace("/projects");
        }}
      />
    </div>
  );
}
