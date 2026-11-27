import { cx } from "@/lib/cx";
import { capitalize } from "@/lib/format";

const segmentColour: Record<string, string> = {
  approved: "bg-ok",
  processed: "bg-ok",
  rejected: "bg-bad",
  failed: "bg-bad",
  pending: "bg-warn",
  processing: "bg-warn",
  draft: "bg-idle/60",
};

/** Proportional bar. The numbers are always repeated as text in the legend (see CountRows). */
export function StackedBar({ counts }: { counts: Record<string, number> }) {
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  if (total === 0) return <div aria-hidden className="h-2.5 rounded-full bg-idle-bg" />;
  return (
    <div aria-hidden className="flex h-2.5 overflow-hidden rounded-full bg-idle-bg">
      {Object.entries(counts).map(([key, n]) =>
        n > 0 ? <div key={key} title={`${capitalize(key)}: ${n}`} className={segmentColour[key] ?? "bg-idle"} style={{ width: `${(n / total) * 100}%` }} /> : null,
      )}
    </div>
  );
}

export function CountRows({ counts, highlight }: { counts: Record<string, number>; highlight?: string[] }) {
  return (
    <dl className="space-y-1.5 text-sm">
      {Object.entries(counts).map(([key, n]) => (
        <div key={key} className="flex items-center justify-between">
          <dt className="flex items-center gap-2 text-muted">
            <span aria-hidden className={cx("size-2 rounded-full", segmentColour[key] ?? "bg-line")} />
            {capitalize(key)}
          </dt>
          <dd className={cx("tabular-nums", n > 0 && highlight?.includes(key) ? "font-semibold text-bad" : "font-medium")}>{n}</dd>
        </div>
      ))}
    </dl>
  );
}
