"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { AuthProvider } from "@/lib/auth";

let browserQueryClient: QueryClient | undefined;

function getQueryClient() {
  // New client per server render (requests must not share a cache); one shared client in the browser.
  const make = () =>
    new QueryClient({
      defaultOptions: {
        queries: {
          staleTime: 15_000,
          refetchOnWindowFocus: false,
          // Don't retry client errors (400/401/403/404): they will not fix themselves.
          retry: (failureCount, error) => {
            const status = (error as { status?: number }).status ?? 0;
            return (status === 0 || status >= 500) && failureCount < 2;
          },
        },
      },
    });
  if (typeof window === "undefined") return make();
  browserQueryClient ??= make();
  return browserQueryClient;
}

export function Providers({ children }: { children: ReactNode }) {
  return (
    <QueryClientProvider client={getQueryClient()}>
      <AuthProvider>{children}</AuthProvider>
    </QueryClientProvider>
  );
}
