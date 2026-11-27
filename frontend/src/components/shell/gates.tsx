"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { LoadingBlock, errorMessage } from "@/components/ui/feedback";
import { useAuth } from "@/lib/auth";

/** Wraps signed-in pages. Redirects to /login when there is no session. */
export function AuthGate({ children }: { children: ReactNode }) {
  const { status, error, retry } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "anonymous") router.replace("/login");
  }, [status, router]);

  if (status === "error") {
    return (
      <div className="mx-auto max-w-md px-6 py-24 text-center">
        <p className="font-medium">We could not confirm your session</p>
        <p className="mt-1 text-sm text-muted">{errorMessage(error)}</p>
        <Button className="mt-4" onClick={retry}>
          Try again
        </Button>
      </div>
    );
  }
  if (status !== "authenticated") return <LoadingBlock label="Checking your session" />;
  return <>{children}</>;
}

/** Wraps login/register. Signed-in users are sent to the dashboard instead. */
export function GuestGate({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "authenticated") router.replace("/dashboard");
  }, [status, router]);

  if (status === "authenticated" || status === "loading") return <LoadingBlock />;
  return <>{children}</>;
}
