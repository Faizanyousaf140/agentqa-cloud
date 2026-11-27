"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { FormError } from "@/components/ui/feedback";
import { Field, Select, TextArea, TextInput } from "@/components/ui/form";
import { Modal } from "@/components/ui/overlay";
import { ApiError } from "@/lib/api";
import { useCreateTestCase, useExecutionChecks, useUpdateTestCase } from "@/lib/queries";
import type { Priority, Severity, TestCase, TestType } from "@/lib/types";
import { PRIORITY_OPTIONS, SEVERITY_OPTIONS, TYPE_OPTIONS } from "./options";

interface Props {
  open: boolean;
  onClose: () => void;
  projectId: number;
  existing?: TestCase;
  onSaved?: (testCase: TestCase) => void;
}

export function TestCaseFormModal(props: Props) {
  return (
    <Modal open={props.open} onClose={props.onClose} title={props.existing ? `Edit ${props.existing.code}` : "New test case"} wide>
      <Form {...props} />
    </Modal>
  );
}

function Form({ onClose, projectId, existing, onSaved }: Props) {
  const create = useCreateTestCase(projectId);
  const update = useUpdateTestCase(projectId, existing?.id ?? 0);
  const checks = useExecutionChecks();

  const [title, setTitle] = useState(existing?.title ?? "");
  const [requirementRef, setRequirementRef] = useState(existing?.requirement_ref ?? "");
  const [description, setDescription] = useState(existing?.description ?? "");
  const [preconditions, setPreconditions] = useState(existing?.preconditions ?? "");
  const [steps, setSteps] = useState<string[]>(existing?.steps.length ? existing.steps : [""]);
  const [expected, setExpected] = useState(existing?.expected_result ?? "");
  const [check, setCheck] = useState(existing?.execution_check ?? "");
  const [testType, setTestType] = useState<TestType>(existing?.test_type ?? "positive");
  const [priority, setPriority] = useState<Priority>(existing?.priority ?? "medium");
  const [severity, setSeverity] = useState<Severity>(existing?.severity ?? "major");
  const [error, setError] = useState<unknown>(null);
  const [localErrors, setLocalErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);

  const serverFields = error instanceof ApiError ? error.fieldErrors : {};
  const fieldErrors = { ...serverFields, ...localErrors };
  const bannerError = error instanceof ApiError && Object.keys(serverFields).length > 0 ? null : error;
  const needsReReview = existing && existing.status !== "draft";

  function setStep(index: number, value: string) {
    setSteps((current) => current.map((s, i) => (i === index ? value : s)));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    const cleanSteps = steps.map((s) => s.trim()).filter(Boolean);
    const problems: Record<string, string> = {};
    if (!title.trim()) problems.title = "Enter a title.";
    if (cleanSteps.length === 0) problems.steps = "Add at least one step.";
    if (!expected.trim()) problems.expected_result = "Describe the expected result.";
    setLocalErrors(problems);
    if (Object.keys(problems).length > 0) return;

    setBusy(true);
    setError(null);
    const input = {
      title: title.trim(),
      requirement_ref: requirementRef.trim(),
      description,
      preconditions,
      steps: cleanSteps,
      expected_result: expected,
      execution_check: check,
      test_type: testType,
      priority,
      severity,
    };
    try {
      const saved = existing ? await update.mutateAsync(input) : await create.mutateAsync(input);
      onSaved?.(saved);
      onClose();
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <FormError error={bannerError} />
      {needsReReview && (
        <p className="rounded-md bg-warn-bg px-3 py-2 text-sm text-warn">
          This test case is {existing.status}. Saving changes returns it to draft, and it must be reviewed again.
        </p>
      )}
      <Field label="Title" error={fieldErrors.title}>
        {(p) => <TextInput {...p} maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />}
      </Field>
      <div className="grid gap-4 sm:grid-cols-3">
        <Field label="Type">
          {(p) => (
            <Select {...p} value={testType} onChange={(e) => setTestType(e.target.value as TestType)}>
              {TYPE_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label="Priority">
          {(p) => (
            <Select {...p} value={priority} onChange={(e) => setPriority(e.target.value as Priority)}>
              {PRIORITY_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label="Severity">
          {(p) => (
            <Select {...p} value={severity} onChange={(e) => setSeverity(e.target.value as Severity)}>
              {SEVERITY_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </div>
      <Field label="Related requirement" error={fieldErrors.requirement_ref} hint={existing?.requirement_id ? undefined : "For example REQ-12 or the requirement title."}>
        {(p) => <TextInput {...p} maxLength={200} value={requirementRef} readOnly={Boolean(existing?.requirement_id)} onChange={(e) => setRequirementRef(e.target.value)} />}
      </Field>
      <Field label="Execution check" error={fieldErrors.execution_check} hint="Optional. Choose a bundled check for the demo checkout.">
        {(p) => (
          <Select {...p} value={check} onChange={(event) => setCheck(event.target.value)} disabled={!checks.data}>
            <option value="">No automated check</option>
            {!checks.data && check && <option value={check}>{check}</option>}
            {checks.data?.map((item) => <option key={item.id} value={item.id}>{item.label} ({item.framework})</option>)}
          </Select>
        )}
      </Field>
      <Field label="Description" error={fieldErrors.description}>
        {(p) => <TextArea {...p} rows={2} value={description} onChange={(e) => setDescription(e.target.value)} />}
      </Field>
      <Field label="Preconditions" error={fieldErrors.preconditions}>
        {(p) => <TextArea {...p} rows={2} value={preconditions} onChange={(e) => setPreconditions(e.target.value)} />}
      </Field>

      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">Steps</legend>
        {steps.map((step, i) => (
          <div key={i} className="flex items-center gap-2">
            <span aria-hidden className="w-6 shrink-0 text-right font-mono text-sm text-muted">
              {i + 1}.
            </span>
            <TextInput aria-label={`Step ${i + 1}`} maxLength={1000} value={step} onChange={(e) => setStep(i, e.target.value)} />
            <Button size="sm" variant="ghost" disabled={steps.length === 1} onClick={() => setSteps((c) => c.filter((_, j) => j !== i))} aria-label={`Remove step ${i + 1}`}>
              Remove
            </Button>
          </div>
        ))}
        {fieldErrors.steps && (
          <p role="alert" className="text-sm text-bad">
            {fieldErrors.steps}
          </p>
        )}
        <Button size="sm" disabled={steps.length >= 50} onClick={() => setSteps((c) => [...c, ""])}>
          Add step
        </Button>
      </fieldset>

      <Field label="Expected result" error={fieldErrors.expected_result}>
        {(p) => <TextArea {...p} rows={2} value={expected} onChange={(e) => setExpected(e.target.value)} />}
      </Field>

      <div className="flex justify-end gap-2 border-t border-line pt-4">
        <Button onClick={onClose}>Cancel</Button>
        <Button type="submit" variant="primary" loading={busy}>
          {existing ? "Save changes" : "Create test case"}
        </Button>
      </div>
    </form>
  );
}
