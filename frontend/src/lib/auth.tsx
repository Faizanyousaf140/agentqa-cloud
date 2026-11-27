"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useMemo, useSyncExternalStore, type ReactNode } from "react";
import { ApiError, api, getSessionMarker, saveSession, subscribeSession, withSessionLock } from "./api";
import type { AuthResponse, User } from "./types";

type Status = "loading" | "authenticated" | "anonymous" | "error";

interface AuthContextValue {
  status: Status;
  user: User | null;
  error: ApiError | null;
  retry: () => void;
  login: (email: string, password: string) => Promise<void>;
  register: (input: { email: string; name: string; password: string }) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();

  const subscribe = useCallback((callback: () => void) => subscribeSession(callback, () => queryClient.clear()), [queryClient]);
  const marker = useSyncExternalStore<string | null | undefined>(subscribe, getSessionMarker, () => undefined);

  const me = useQuery({
    queryKey: ["me", marker],
    queryFn: () => api<User>("/auth/me/"),
    enabled: Boolean(marker),
    staleTime: Infinity,
    retry: false,
  });

  let status: Status;
  if (marker === undefined) status = "loading";
  else if (!marker) status = "anonymous";
  else if (me.data) status = "authenticated";
  else if (me.isError) status = "error";
  else status = "loading";

  const startSession = useCallback(
    (data: AuthResponse) => {
      const session = `${Date.now()}-${Math.random()}`;
      queryClient.clear(); // never show the previous user's cached data
      queryClient.setQueryData(["me", session], data.user);
      saveSession(session);
    },
    [queryClient],
  );

  const login = useCallback(
    (email: string, password: string) => withSessionLock(async () => {
      startSession(await api<AuthResponse>("/auth/session/login/", { method: "POST", json: { email, password }, auth: false }));
    }),
    [startSession],
  );

  const register = useCallback(
    (input: { email: string; name: string; password: string }) => withSessionLock(async () => {
      startSession(await api<AuthResponse>("/auth/session/register/", { method: "POST", json: input, auth: false }));
    }),
    [startSession],
  );

  const logout = useCallback(() => withSessionLock(async () => {
    await api("/auth/session/logout/", { method: "POST", auth: false });
    saveSession(null);
    queryClient.clear();
  }), [queryClient]);

  const { data: user, error: meError, refetch } = me;
  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user: user ?? null,
      error: meError instanceof ApiError ? meError : null,
      retry: () => void refetch(),
      login,
      register,
      logout,
    }),
    [status, user, meError, refetch, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
