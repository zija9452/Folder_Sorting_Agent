"use client";

// Step 2 result: numbers, customers and a preview of what was found.
import { useMemo, useState } from "react";
import type { ScanResult } from "@/lib/api";
import { Stat } from "./ui";

const UNKNOWN = "Unknown Customer";
type Filter = "all" | "unknown" | "customer" | "other";

export function ScanSummary({ result }: { result: ScanResult }) {
  const [filter, setFilter] = useState<Filter>("all");
  const [query, setQuery] = useState("");

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return result.preview.filter((r) => {
      if (filter === "unknown" && r.group !== UNKNOWN) return false;
      if (filter === "customer" && (r.kind !== "Customer" || r.group === UNKNOWN)) return false;
      if (filter === "other" && r.kind !== "Other") return false;
      return !q || r.name.toLowerCase().includes(q) || r.group.toLowerCase().includes(q);
    });
  }, [result.preview, filter, query]);

  const maxYear = Math.max(1, ...result.years.map(([, n]) => n));

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        <Stat label="Items to sort" value={result.items.toLocaleString()} />
        <Stat label="Customer projects" value={result.customer_projects.toLocaleString()} />
        <Stat label="Other items" value={result.other_items.toLocaleString()} />
        <Stat label="Customer not found" value={result.unknown.toLocaleString()} tone={result.unknown ? "warn" : "ok"} />
        <Stat label={`${result.files.toLocaleString()} files`} value={`${result.size_gb} GB`} />
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <div>
          <h3 className="mb-2 text-sm font-semibold">Items per year</h3>
          <ul className="space-y-1 text-sm">
            {result.years.map(([y, n]) => (
              <li key={y} className="flex items-center gap-2">
                <span className="w-12 tabular-nums text-muted">{y}</span>
                <span className="h-3 rounded-sm bg-accent" style={{ width: `${Math.max(2, (n / maxYear) * 70)}%` }} />
                <span className="tabular-nums">{n}</span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3 className="mb-2 text-sm font-semibold">Customers found</h3>
          <div className="flex flex-wrap gap-1.5">
            {result.customers.map(([c, n]) => (
              <span
                key={c}
                className={`rounded-full px-2.5 py-1 text-xs ${
                  c === UNKNOWN ? "bg-warn-soft text-warn" : "bg-accent-soft"
                }`}
              >
                {c} · {n}
              </span>
            ))}
          </div>
        </div>
      </div>

      <div>
        <div className="mb-2 flex flex-wrap items-center gap-2">
          {(["all", "unknown", "customer", "other"] as Filter[]).map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => setFilter(f)}
              className={`rounded-full border px-3 py-1 text-xs capitalize ${
                filter === f ? "border-accent bg-accent-soft" : "border-line"
              }`}
            >
              {f === "unknown" ? "Customer not found" : f}
            </button>
          ))}
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search name or customer"
            className="ml-auto w-full rounded-lg border border-line bg-card px-3 py-1.5 text-sm sm:w-64"
          />
        </div>
        <div className="max-h-96 overflow-auto rounded-lg border border-line">
          <table className="w-full text-left text-sm">
            <thead className="sticky top-0 bg-card text-xs text-muted">
              <tr className="border-b border-line">
                <th className="px-3 py-2">Customer / Category</th>
                <th className="px-3 py-2">Folder / File</th>
                <th className="px-3 py-2">Last modified</th>
                <th className="px-3 py-2 text-right">Files</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.source} className={`border-b border-line ${r.group === UNKNOWN ? "bg-warn-soft" : ""}`}>
                  <td className="px-3 py-1.5 whitespace-nowrap">
                    {r.kind === "Other" && <span className="mr-1 text-xs text-muted">Other ·</span>}
                    {r.group}
                  </td>
                  <td className="max-w-md truncate px-3 py-1.5" title={r.source}>
                    {r.name}
                  </td>
                  <td className="px-3 py-1.5 whitespace-nowrap tabular-nums">{r.date}</td>
                  <td className="px-3 py-1.5 text-right tabular-nums">{r.files}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-1 text-xs text-muted">
          Showing the first {result.preview.length} items. The Excel plan has all {result.items}.
        </p>
      </div>

      {result.errors.length > 0 && (
        <details className="text-sm">
          <summary className="cursor-pointer text-warn">{result.errors.length} folders could not be read</summary>
          <ul className="mt-2 space-y-1 text-xs text-muted">
            {result.errors.map((e) => (
              <li key={e} className="break-all">
                {e}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
