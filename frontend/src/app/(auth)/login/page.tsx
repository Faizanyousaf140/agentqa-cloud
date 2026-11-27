"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Field, TextInput } from "@/components/ui/form";
import { FormError } from "@/components/ui/feedback";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email, password);
      router.replace("/dashboard");
    } catch (err) {
      // The API says "No active account found"; for users "email or password" is clearer.
      setError(err instanceof ApiError && err.status === 401 ? new ApiError(401, err.code, "Email or password is incorrect.") : err);
      setBusy(false);
    }
  }

  return (
    <>
      <title>Sign in</title>
      <h1 className="text-2xl font-semibold tracking-tight">Sign in</h1>
      <p className="mt-1 text-sm text-muted">Review requirements, test cases and project quality in one place.</p>
      <form onSubmit={onSubmit} className="mt-6 space-y-4 rounded-xl border border-line bg-surface p-6">
        <FormError error={error} />
        <Field label="Email">
          {(p) => <TextInput {...p} type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />}
        </Field>
        <Field label="Password">
          {(p) => <TextInput {...p} type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />}
        </Field>
        <Button type="submit" variant="primary" loading={busy} className="w-full">
          Sign in
        </Button>
      </form>
      <p className="mt-4 text-center text-sm text-muted">
        New here?{" "}
        <Link href="/register" className="font-medium text-link underline">
          Create an account
        </Link>
      </p>
    </>
  );
}
