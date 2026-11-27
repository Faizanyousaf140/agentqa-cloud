"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { FormError } from "@/components/ui/feedback";
import { useAuth } from "@/lib/auth";
import { cx } from "@/lib/cx";

const nav = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/projects", label: "Projects" },
];

export function Logo() {
  return (
    <span className="inline-flex items-center gap-2 font-semibold tracking-tight">
      <svg aria-hidden viewBox="0 0 24 24" className="size-6" fill="none">
        <rect width="24" height="24" rx="6" fill="var(--color-primary)" />
        <path d="m7 12.5 3.2 3.2L17 8.5" stroke="white" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      AgentQA Cloud
    </span>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuth();
  const [signingOut, setSigningOut] = useState(false);
  const [logoutError, setLogoutError] = useState<unknown>(null);

  async function signOut() {
    setSigningOut(true);
    setLogoutError(null);
    try {
      await logout();
      router.replace("/login");
    } catch (error) {
      setLogoutError(error);
    } finally {
      setSigningOut(false);
    }
  }

  return (
    <div className="flex min-h-dvh flex-col md:flex-row">
      <aside className="flex shrink-0 flex-wrap md:flex-nowrap items-center gap-x-6 gap-y-2 border-b border-line bg-surface px-4 py-3 md:sticky md:top-0 md:h-dvh md:w-60 md:flex-col md:items-stretch md:gap-6 md:border-r md:border-b-0 md:px-4 md:py-5">
        <Link href="/dashboard" className="md:px-2">
          <Logo />
        </Link>
        <nav aria-label="Main" className="flex gap-1 md:flex-col">
          {nav.map((item) => {
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cx(
                  "rounded-md px-3 py-2 text-sm font-medium",
                  active ? "bg-canvas text-ink" : "text-muted hover:bg-canvas hover:text-ink",
                )}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
        <div className="ml-auto flex min-w-0 items-center gap-3 md:mt-auto md:ml-0 md:flex-col md:items-stretch md:gap-2 md:border-t md:border-line md:pt-4">
          <div className="min-w-0 md:px-2">
            <p className="truncate text-sm font-medium">{user?.name || "Account"}</p>
            <p className="truncate text-xs text-muted">{user?.email}</p>
          </div>
          <FormError error={logoutError} />
          <Button size="sm" loading={signingOut} onClick={signOut}>
            Sign out
          </Button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 px-4 py-6 md:px-10 md:py-8">
        <div className="mx-auto max-w-6xl">{children}</div>
      </main>
    </div>
  );
}
