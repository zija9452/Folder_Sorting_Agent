"use client";

// Step 1: choose the drive (or a folder inside it) to scan.
import { useEffect, useState } from "react";
import { api, serverOf, type Drive, type FolderList } from "@/lib/api";
import { DriveIcon, FolderIcon, RefreshIcon, SearchIcon } from "./icons";
import { Button } from "./ui";

// Network computers the user opened before (kept only in this browser)
const SERVERS_KEY = "folder-sorter.servers";

function loadServers(): string[] {
  try {
    return JSON.parse(localStorage.getItem(SERVERS_KEY) ?? "[]");
  } catch {
    return [];
  }
}

function rememberServer(server: string, list: string[]): string[] {
  const next = [server, ...list.filter((s) => s.toLowerCase() !== server.toLowerCase())].slice(0, 8);
  try {
    localStorage.setItem(SERVERS_KEY, JSON.stringify(next));
  } catch {
    /* storage not available: just don't remember */
  }
  return next;
}

type Props = {
  source: string;
  onSource: (path: string) => void;
  disabled: boolean;
};

export function SourcePicker({ source, onSource, disabled }: Props) {
  const [drives, setDrives] = useState<Drive[]>([]);
  const [error, setError] = useState("");
  const [browser, setBrowser] = useState<FolderList | null>(null);

  const loadDrives = () =>
    api
      .drives()
      .then((d) => {
        setDrives(d);
        setError("");
      })
      .catch((e: Error) => setError(e.message));

  const [servers, setServers] = useState<string[]>([]);
  const [typed, setTyped] = useState("");

  useEffect(() => {
    loadDrives();
    const t = setTimeout(() => setServers(loadServers()), 0);
    return () => clearTimeout(t);
  }, []);

  const browse = (path: string) =>
    api
      .folders(path)
      .then((list) => {
        setBrowser(list);
        setError("");
        const server = serverOf(list.path);
        if (server) setServers((s) => rememberServer(server, s));
      })
      .catch((e: Error) => setError(e.message));

  const openTyped = () => {
    let p = typed.trim().replace(/\//g, "\\");
    if (!p) return;
    if (!p.startsWith("\\\\") && !/^[A-Za-z]:/.test(p)) p = "\\\\" + p; // "srv-1" -> "\\srv-1"
    browse(p);
  };

  return (
    <div className="space-y-4">
      {error && <p className="text-sm text-danger">{error}</p>}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {drives.map((d) => {
          const selected = source.toUpperCase().startsWith(d.root.toUpperCase());
          const pct = d.total_gb ? Math.round((d.used_gb / d.total_gb) * 100) : 0;
          return (
            <button
              key={d.root}
              type="button"
              disabled={disabled}
              aria-pressed={selected}
              onClick={() => {
                onSource(d.root);
                setBrowser(null);
              }}
              className={`group rounded-xl border p-4 text-left transition disabled:opacity-50 ${
                selected
                  ? "border-accent bg-accent-soft ring-2 ring-accent/20"
                  : "border-line bg-card hover:border-accent/60 hover:shadow-sm"
              }`}
            >
              <div className="flex items-center gap-3">
                <span
                  className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg ${
                    selected ? "bg-accent text-white" : "bg-bg text-muted group-hover:text-accent"
                  }`}
                >
                  <DriveIcon width={20} height={20} />
                </span>
                <div className="min-w-0">
                  <div className="truncate font-semibold">{d.label || "Local Disk"}</div>
                  <div className="text-xs text-muted">{d.root.replace("\\", "")}</div>
                </div>
              </div>
              <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-line">
                <div className={`h-full ${pct > 90 ? "bg-warn" : "bg-accent"}`} style={{ width: `${pct}%` }} />
              </div>
              <div className="mt-1.5 text-xs text-muted">
                {fmtGb(d.free_gb)} free of {fmtGb(d.total_gb)}
              </div>
            </button>
          );
        })}
      </div>

      {/* Network server (\\srv-1) or any folder path */}
      <div className="rounded-xl border border-line p-3">
        <label htmlFor="typed-path" className="text-sm font-medium">
          Network server or folder path
        </label>
        <div className="mt-2 flex flex-col gap-2 sm:flex-row">
          <input
            id="typed-path"
            value={typed}
            disabled={disabled}
            onChange={(e) => setTyped(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && openTyped()}
            placeholder="\\srv-1   or   \\srv-1\D\Designs   or   F:\Work"
            className="min-w-0 flex-1 rounded-lg border border-line bg-card px-3 py-2 font-mono text-sm outline-none focus:border-accent focus:ring-4 focus:ring-accent/15"
          />
          <Button disabled={disabled || !typed.trim()} onClick={openTyped} icon={<SearchIcon width={16} height={16} />}>
            Open
          </Button>
        </div>
        {servers.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
            <span className="text-muted">Recent:</span>
            {servers.map((s) => (
              <button
                key={s}
                type="button"
                disabled={disabled}
                onClick={() => browse(s)}
                className="rounded-full border border-line bg-card px-3 py-1 font-mono hover:border-accent hover:text-accent"
              >
                {s}
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="flex flex-col gap-3 rounded-xl bg-bg p-3 sm:flex-row sm:items-center">
        <div className="flex min-w-0 flex-1 items-center gap-2 text-sm">
          <FolderIcon className="shrink-0 text-muted" />
          <span className="text-muted">Scan:</span>
          <code className="truncate font-medium" title={source}>
            {source || "choose a drive above"}
          </code>
        </div>
        <div className="flex shrink-0 gap-2">
          <Button variant="secondary" disabled={disabled || !source} onClick={() => browse(source)}>
            Choose a folder inside…
          </Button>
          <Button variant="secondary" disabled={disabled} onClick={loadDrives} icon={<RefreshIcon width={16} height={16} />}>
            <span className="sr-only sm:not-sr-only">Refresh</span>
          </Button>
        </div>
      </div>

      {browser && (
        <div className="overflow-hidden rounded-xl border border-line">
          <div className="flex flex-col gap-2 border-b border-line bg-bg px-3 py-2 sm:flex-row sm:items-center sm:justify-between">
            <code className="truncate text-sm" title={browser.path}>
              {browser.path}
            </code>
            <div className="flex shrink-0 gap-2">
              {browser.parent && (
                <Button variant="secondary" onClick={() => browse(browser.parent!)}>
                  ↑ Up
                </Button>
              )}
              <Button
                disabled={/^\\\\[^\\]+\\?$/.test(browser.path)}
                onClick={() => {
                  onSource(browser.path);
                  setBrowser(null);
                }}
              >
                {/^\\\\[^\\]+\\?$/.test(browser.path) ? "Pick a shared folder below" : "Use this folder"}
              </Button>
            </div>
          </div>
          <ul className="max-h-72 overflow-auto py-1 text-sm">
            {browser.folders.length === 0 && <li className="px-4 py-3 text-muted">No sub-folders here.</li>}
            {browser.folders.map((f) => (
              <li key={f.path}>
                <button
                  type="button"
                  onClick={() => browse(f.path)}
                  className="flex w-full items-center gap-2 px-4 py-2 text-left hover:bg-accent-soft"
                >
                  <FolderIcon width={16} height={16} className="shrink-0 text-accent" />
                  <span className="truncate">{f.name}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function fmtGb(gb: number): string {
  return gb >= 1000 ? `${(gb / 1000).toFixed(1)} TB` : `${gb} GB`;
}
