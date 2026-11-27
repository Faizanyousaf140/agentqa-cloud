/** Fetch wrapper for the Django API. Browser credentials live in HttpOnly cookies. */

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1").replace(/\/$/, "");

const SESSION_KEY = "agentqa.session";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details: unknown = null,
  ) {
    super(message);
    this.name = "ApiError";
  }

  /** Field-level messages from a 400 response, e.g. {"email": ["Already exists."]}. */
  get fieldErrors(): Record<string, string> {
    const out: Record<string, string> = {};
    if (this.details && typeof this.details === "object" && !Array.isArray(this.details)) {
      for (const [field, value] of Object.entries(this.details as Record<string, unknown>)) {
        out[field] = flatten(value);
      }
    }
    return out;
  }
}

function flatten(value: unknown): string {
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map(flatten).filter(Boolean).join(" ");
  if (value && typeof value === "object") return Object.values(value).map(flatten).filter(Boolean).join(" ");
  return "";
}

// A non-secret marker keys the browser session cache across tabs.
let memorySession: string | null = null;
const listeners = new Set<() => void>();

export function getSessionMarker(): string | null {
  try {
    return localStorage.getItem(SESSION_KEY);
  } catch {
    return memorySession;
  }
}

export function saveSession(marker: string | null) {
  memorySession = marker;
  try {
    if (marker) localStorage.setItem(SESSION_KEY, marker);
    else localStorage.removeItem(SESSION_KEY);
  } catch {
    /* The marker stays in memory when storage is unavailable. */
  }
  listeners.forEach((listener) => listener());
}

export function subscribeSession(callback: () => void, onExternalChange: () => void) {
  const update = (event: StorageEvent) => {
    if (event.key === SESSION_KEY || event.key === null) {
      onExternalChange();
      callback();
    }
  };
  try {
    localStorage.removeItem("agentqa.access");
    localStorage.removeItem("agentqa.refresh");
  } catch {
    /* Storage is unavailable. */
  }
  listeners.add(callback);
  window.addEventListener("storage", update);
  return () => {
    listeners.delete(callback);
    window.removeEventListener("storage", update);
  };
}

export async function withSessionLock<T>(action: () => Promise<T>): Promise<T> {
  return navigator.locks ? await navigator.locks.request("agentqa-session", action) : action();
}

// ---- requests -----------------------------------------------------------------------

interface RequestOptions {
  method?: string;
  json?: unknown;
  form?: FormData;
  /** Set false for login/register, which must not trigger the refresh/logout logic. */
  auth?: boolean;
}

async function send(path: string, options: RequestOptions): Promise<Response> {
  const headers: Record<string, string> = { Accept: "application/json" };
  let body: BodyInit | undefined;
  if (options.form) {
    body = options.form; // the browser sets the multipart boundary itself
  } else if (options.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.json);
  }
  try {
    return await fetch(`${API_URL}${path}`, { method: options.method ?? "GET", headers, body, credentials: "include" });
  } catch {
    throw new ApiError(0, "network_error", "Cannot reach the server. Check your connection and try again.");
  }
}

let inflightRefresh: Promise<boolean> | null = null;

async function doRefresh(): Promise<boolean> {
  if (!getSessionMarker()) return false;
  try {
    await api("/auth/session/refresh/", { method: "POST", auth: false });
    return true;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      saveSession(null);
      return false;
    }
    throw error;
  }
}

function refreshAccessToken(): Promise<boolean> {
  if (!inflightRefresh) {
    inflightRefresh = withSessionLock(doRefresh).finally(() => {
      inflightRefresh = null;
    });
  }
  return inflightRefresh;
}

export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const useAuth = options.auth !== false;
  let res = await send(path, options);
  if (res.status === 401 && useAuth && await refreshAccessToken()) res = await send(path, options);

  if (res.status === 204) return undefined as T;

  let payload: unknown = null;
  try {
    payload = await res.json();
  } catch {
    /* empty or non-JSON body */
  }

  if (!res.ok) {
    const err = (payload as { error?: { code?: string; message?: string; details?: unknown } } | null)?.error;
    throw new ApiError(res.status, err?.code ?? "error", err?.message ?? `Request failed (${res.status}).`, err?.details ?? null);
  }
  return payload as T;
}

export function toQuery(params: Record<string, string | number | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}
