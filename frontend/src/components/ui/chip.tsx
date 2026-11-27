import type { ReactNode } from "react";
import { cx } from "@/lib/cx";
import { capitalize } from "@/lib/format";

type Tone = "ok" | "bad" | "warn" | "idle";

const tones: Record<Tone, string> = {
  ok: "bg-ok-bg text-ok",
  bad: "bg-bad-bg text-bad",
  warn: "bg-warn-bg text-warn",
  idle: "bg-idle-bg text-idle",
};

const icons: Record<Tone, ReactNode> = {
  ok: <path d="m3.5 8.5 3 3 6-7" />, // check
  bad: <path d="m4 4 8 8M12 4l-8 8" />, // cross
  warn: <path d="M8 4v4.5l2.5 1.5" />, // clock
  idle: <circle cx="8" cy="8" r="2.5" />, // dot
};

/** Status is shown with an icon AND a label, never colour alone. */
export function Chip({ tone, children, icon = true }: { tone: Tone; children: ReactNode; icon?: boolean }) {
  return (
    <span className={cx("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium", tones[tone])}>
      {icon && (
        <svg aria-hidden viewBox="0 0 16 16" className="size-3" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          {icons[tone]}
        </svg>
      )}
      {children}
    </span>
  );
}

const statusTone: Record<string, Tone> = {
  approved: "ok",
  processed: "ok",
  indexed: "ok",
  indexing: "warn",
  skipped: "idle",
  rejected: "bad",
  failed: "bad",
  pending: "warn",
  processing: "warn",
  draft: "idle",
  queued: "warn",
  running: "warn",
  passed: "ok",
  error: "bad",
};

export function StatusChip({ status }: { status: string }) {
  return <Chip tone={statusTone[status] ?? "idle"}>{capitalize(status)}</Chip>;
}

/** Plain attribute label (type, priority): no icon, neutral. */
export function Tag({ children }: { children: ReactNode }) {
  return <span className="inline-block rounded border border-line px-1.5 py-0.5 text-xs text-muted">{children}</span>;
}
