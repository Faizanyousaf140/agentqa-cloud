import type { Priority, Severity, TestType } from "@/lib/types";

export const TYPE_OPTIONS: Array<{ value: TestType; label: string }> = [
  { value: "positive", label: "Positive" },
  { value: "negative", label: "Negative" },
  { value: "boundary", label: "Boundary" },
  { value: "edge", label: "Edge case" },
];

export const PRIORITY_OPTIONS: Array<{ value: Priority; label: string }> = [
  { value: "low", label: "Low" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
  { value: "critical", label: "Critical" },
];

export const SEVERITY_OPTIONS: Array<{ value: Severity; label: string }> = [
  { value: "trivial", label: "Trivial" },
  { value: "minor", label: "Minor" },
  { value: "major", label: "Major" },
  { value: "critical", label: "Critical" },
];

export const typeLabel = (v: string) => TYPE_OPTIONS.find((o) => o.value === v)?.label ?? v;
