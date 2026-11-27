"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { FormError } from "@/components/ui/feedback";
import { Field, TextArea, TextInput } from "@/components/ui/form";
import { ApiError } from "@/lib/api";
import type { Project } from "@/lib/types";
import type { ProjectInput } from "@/lib/queries";

interface Props {
  initial?: Pick<Project, "name" | "description" | "base_url">;
  submitLabel: string;
  onSubmit: (input: ProjectInput) => Promise<void>;
  onCancel?: () => void;
}

export function ProjectForm({ initial, submitLabel, onSubmit, onCancel }: Props) {
  const [name, setName] = useState(initial?.name ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [baseUrl, setBaseUrl] = useState(initial?.base_url ?? "");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const fields = error instanceof ApiError ? error.fieldErrors : {};
  const bannerError = error instanceof ApiError && Object.keys(fields).length > 0 ? null : error;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await onSubmit({ name, description, base_url: baseUrl });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <FormError error={bannerError} />
      <Field label="Project name" error={fields.name}>
        {(p) => <TextInput {...p} required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />}
      </Field>
      <Field label="Description" error={fields.description}>
        {(p) => <TextArea {...p} rows={3} value={description} onChange={(e) => setDescription(e.target.value)} />}
      </Field>
      <Field label="Application URL" error={fields.base_url} hint="The web address of the application you are testing. Optional.">
        {(p) => <TextInput {...p} type="url" placeholder="https://staging.example.com" value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} />}
      </Field>
      <div className="flex justify-end gap-2">
        {onCancel && <Button onClick={onCancel}>Cancel</Button>}
        <Button type="submit" variant="primary" loading={busy}>
          {submitLabel}
        </Button>
      </div>
    </form>
  );
}
