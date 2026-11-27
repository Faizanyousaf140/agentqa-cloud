import { Chip } from "@/components/ui/chip";
import type { GenerationProvider, RequirementKind, WorkflowRun } from "@/lib/types";

export const requirementKinds: Record<RequirementKind, string> = {
  functional: "Functional",
  non_functional: "Non-functional",
};

export const providerLabels: Record<GenerationProvider, string> = {
  rules: "Rule-based",
  openai: "OpenAI",
  anthropic: "Anthropic",
};

export function WorkflowStatus({ run }: { run: WorkflowRun }) {
  const status = {
    queued: { tone: "warn", label: "Queued" },
    running: { tone: "warn", label: "Running" },
    succeeded: { tone: "ok", label: "Completed" },
    failed: { tone: "bad", label: "Failed" },
  } as const;
  const { tone, label } = status[run.status];
  const unit = run.kind === "analysis" ? "requirement" : "new draft";

  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
      <Chip tone={tone}>{label}</Chip>
      <span className="text-muted">{providerLabels[run.provider]}</span>
      {run.status === "succeeded" && (
        <span className="text-muted">{run.output_count} {unit}{run.output_count === 1 ? "" : "s"}</span>
      )}
      {run.discarded_count > 0 && <span className="text-muted">{run.discarded_count} skipped</span>}
      {run.error_message && <span className="basis-full wrap-break-word text-bad">{run.error_message}</span>}
    </div>
  );
}
