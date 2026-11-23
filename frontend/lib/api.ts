// Small wrapper around the Python API.
// In development the API runs on port 8765; in the built app it is the same origin.
const BASE = process.env.NEXT_PUBLIC_API ?? "";

export type Drive = { root: string; label: string; total_gb: number; free_gb: number; used_gb: number };
export type FolderList = { path: string; parent: string | null; folders: { name: string; path: string }[] };
export type PreviewRow = { kind: string; group: string; name: string; date: string; files: number; source: string };
export type ScanResult = {
  plan: string;
  items: number;
  customer_projects: number;
  other_items: number;
  unknown: number;
  files: number;
  size_gb: number;
  years: [number, number][];
  customers: [string, number][];
  errors: string[];
  preview: PreviewRow[];
};
export type SortResult = { moved: number; skipped: number; failed: number; excel: string };
export type UndoResult = { restored: number; skipped: number; failed: number; problems: string[] };
export type CleanupResult = { removed: number; kept: number };
export type Status = {
  state: "idle" | "scanning" | "sorting" | "undoing" | "cleaning" | "done" | "error";
  action: "" | "scan" | "sort" | "undo" | "cleanup";
  done: number;
  total: number;
  current: string;
  message: string;
  result: Partial<ScanResult & SortResult & UndoResult & CleanupResult>;
};
export type PlanInfo = {
  exists: boolean;
  plan: string;
  can_undo: boolean;
  locked: boolean;
  source: string | null;
  rows?: number;
  to_move?: number;
  moved?: number;
  unknown?: number;
};

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail ?? `Request failed (${res.status})`);
  return body as T;
}

const post = <T,>(path: string, data: unknown) => call<T>(path, { method: "POST", body: JSON.stringify(data) });

export const api = {
  drives: () => call<Drive[]>("/api/drives"),
  folders: (path: string) => call<FolderList>(`/api/folders?path=${encodeURIComponent(path)}`),
  status: () => call<Status>("/api/status"),
  plan: (output: string) => call<PlanInfo>(`/api/plan?output=${encodeURIComponent(output)}`),
  scan: (source: string, output: string) => post("/api/scan", { source, output }),
  sort: (output: string) => post("/api/sort", { output }),
  undo: (output: string) => post("/api/undo", { output }),
  cleanup: (output: string) => post("/api/cleanup", { output }),
  open: (path: string) => post("/api/open", { path }),
};

/** Root of a path: "F:\a\b" -> "F:\",  "\\srv-1\D\a" -> "\\srv-1\D\" */
export function driveOf(path: string): string {
  const unc = /^\\\\[^\\]+\\[^\\]+/.exec(path);
  if (unc) return unc[0] + "\\";
  const m = /^[A-Za-z]:/.exec(path);
  return m ? m[0].toUpperCase() + "\\" : path;
}

/** "\\srv-1\D\a" -> "\\srv-1" (or null for a local path) */
export function serverOf(path: string): string | null {
  const m = /^\\\\[^\\]+/.exec(path);
  return m ? m[0] : null;
}
