"use client";

import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import {
  api,
  driveOf,
  type CleanupResult,
  type PlanInfo,
  type ScanResult,
  type SortResult,
  type Status,
  type UndoResult,
} from "@/lib/api";
import { SourcePicker } from "@/components/SourcePicker";
import { ScanSummary } from "@/components/ScanSummary";
import { Button, Notice, ProgressBar, StepBadge, StepCard, type StepState } from "@/components/ui";
import {
  BroomIcon,
  FolderIcon,
  SearchIcon,
  SheetIcon,
  ShieldIcon,
  SortIcon,
  UndoIcon,
} from "@/components/icons";

const BUSY: Status["state"][] = ["scanning", "sorting", "undoing", "cleaning"];
type Confirm = "sort" | "undo" | "cleanup";

const CONFIRM_TEXT: Record<Confirm, { title: string; button: string }> = {
  sort: { title: "Start sorting?", button: "Yes, sort now" },
  undo: { title: "Undo the last sort?", button: "Yes, undo" },
  cleanup: { title: "Finish and remove empty folders?", button: "Yes, finish" },
};

const TASK_LABEL: Record<string, string> = {
  scanning: "Scanning",
  sorting: "Sorting",
  undoing: "Undoing",
  cleaning: "Removing empty folders",
};

export default function Home() {
  const [source, setSource] = useState("");
  const [output, setOutput] = useState("");
  const [status, setStatus] = useState<Status | null>(null);
  const [scan, setScan] = useState<ScanResult | null>(null);
  const [sorted, setSorted] = useState<SortResult | null>(null);
  const [undone, setUndone] = useState<UndoResult | null>(null);
  const [cleaned, setCleaned] = useState<CleanupResult | null>(null);
  const [plan, setPlan] = useState<PlanInfo | null>(null);
  const [error, setError] = useState("");
  const [confirm, setConfirm] = useState<Confirm | null>(null);
  const lastState = useRef<Status["state"]>("idle");
  const outputRef = useRef("");
  useEffect(() => {
    outputRef.current = output;
  }, [output]);

  const busy = status ? BUSY.includes(status.state) : false;

  const refreshPlan = useCallback(async (out: string) => {
    if (!out) return setPlan(null);
    try {
      setPlan(await api.plan(out));
    } catch {
      setPlan(null);
    }
  }, []);

  // Choosing a source suggests "<drive>\Sorted" as the output folder
  const chooseSource = (path: string) => {
    setSource(path);
    const out = driveOf(path) + "Sorted";
    setOutput(out);
    setScan(null);
    setSorted(null);
    setUndone(null);
    setCleaned(null);
    refreshPlan(out);
  };

  // Poll the server while a task is running, and pick up the result when it ends
  const poll = useCallback(async () => {
    try {
      const s = await api.status();
      setStatus(s);
      const wasBusy = BUSY.includes(lastState.current);
      if (wasBusy && s.state === "done") {
        if (s.action === "scan") setScan(s.result as ScanResult);
        if (s.action === "sort") setSorted(s.result as SortResult);
        if (s.action === "undo") setUndone(s.result as UndoResult);
        if (s.action === "cleanup") setCleaned(s.result as CleanupResult);
      }
      if (wasBusy && s.state === "error") setError(s.message);
      if (wasBusy && !BUSY.includes(s.state)) refreshPlan(outputRef.current);
      lastState.current = s.state;
    } catch {
      setError("Cannot reach Folder Sorter. Is the app still running (icon next to the clock)?");
    }
  }, [refreshPlan]);

  // Check once on load (a task may still be running from before a page refresh)
  useEffect(() => {
    const t = setTimeout(poll, 0);
    return () => clearTimeout(t);
  }, [poll]);

  useEffect(() => {
    if (!busy) return;
    const t = setInterval(poll, 700);
    return () => clearInterval(t);
  }, [busy, poll]);

  const run = async (fn: () => Promise<unknown>) => {
    setError("");
    try {
      await fn();
      lastState.current = "scanning"; // mark as busy so the result is picked up
      await poll();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const startScan = () => {
    setScan(null);
    setSorted(null);
    setUndone(null);
    setCleaned(null);
    run(() => api.scan(source, output));
  };

  const openPath = (p: string) => api.open(p).catch((e: Error) => setError(e.message));

  // ---- step states ----
  const hasPlan = !!plan?.exists;
  const hasSorted = !!plan?.can_undo;
  const doneFlags = [!!source, hasPlan, hasSorted || !!cleaned, !!cleaned];
  const firstOpen = doneFlags.indexOf(false);
  const stepState = (i: number, unlocked: boolean): StepState =>
    doneFlags[i] && i !== firstOpen ? "done" : unlocked ? "active" : "locked";
  const steps = [
    { id: "step-drive", title: "Choose the drive", state: stepState(0, true) },
    { id: "step-scan", title: "Scan & review", state: stepState(1, !!source) },
    { id: "step-sort", title: "Sort", state: stepState(2, hasPlan) },
    { id: "step-finish", title: "Check & finish", state: stepState(3, hasSorted) },
  ];

  return (
    <div className="min-h-screen pb-28">
      {/* Top bar */}
      <header className="border-b border-line bg-card/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-4">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-accent text-white shadow-sm">
            <FolderIcon width={22} height={22} />
          </span>
          <div className="min-w-0 flex-1">
            <h1 className="text-lg font-semibold leading-6">Folder Sorter</h1>
            <p className="truncate text-xs text-muted">Sort design projects by year, customer and month</p>
          </div>
          <StatusPill status={status} />
        </div>
      </header>

      <div className="mx-auto grid max-w-6xl gap-6 px-4 pt-6 lg:grid-cols-[250px_1fr]">
        {/* Side panel */}
        <aside className="space-y-4 lg:sticky lg:top-6 lg:self-start">
          <nav aria-label="Steps" className="rounded-2xl border border-line bg-card p-3">
            <ol className="space-y-1">
              {steps.map((s, i) => (
                <li key={s.id}>
                  <a
                    href={`#${s.id}`}
                    className={`flex items-center gap-3 rounded-lg px-2 py-2 text-sm transition hover:bg-bg ${
                      s.state === "locked" ? "text-muted" : ""
                    } ${s.state === "active" ? "font-semibold" : ""}`}
                  >
                    <StepBadge n={i + 1} state={s.state} />
                    {s.title}
                  </a>
                </li>
              ))}
            </ol>
          </nav>

          <div className="hidden rounded-2xl border border-line bg-card p-4 lg:block">
            <h3 className="mb-3 text-xs font-semibold tracking-wide text-muted uppercase">Result looks like</h3>
            <LayoutPreview />
          </div>

          <div className="hidden rounded-2xl border border-line bg-card p-4 text-sm lg:block">
            <h3 className="mb-2 flex items-center gap-2 text-xs font-semibold tracking-wide text-muted uppercase">
              <ShieldIcon width={16} height={16} /> Safe by design
            </h3>
            <ul className="space-y-1.5 text-muted">
              <li>Project folders stay whole</li>
              <li>Duplicates are kept, same names get (1)</li>
              <li>No file is ever deleted</li>
              <li>Everything can be undone</li>
            </ul>
          </div>
        </aside>

        {/* Steps */}
        <main className="min-w-0 space-y-5">
          {error && (
            <Notice tone="error" onClose={() => setError("")}>
              {error}
            </Notice>
          )}

          <StepCard
            id="step-drive"
            n={1}
            title="Choose the drive"
            hint="Pick the hard disk to sort, or a folder inside it."
            state={steps[0].state}
          >
            <SourcePicker source={source} onSource={chooseSource} disabled={busy} />
            {source && (
              <div className="mt-4">
                <label htmlFor="output" className="text-sm font-medium">
                  Sorted data goes to
                </label>
                <input
                  id="output"
                  value={output}
                  disabled={busy}
                  onChange={(e) => setOutput(e.target.value)}
                  onBlur={() => refreshPlan(output)}
                  className="mt-1 w-full rounded-lg border border-line bg-card px-3 py-2 text-sm outline-none focus:border-accent focus:ring-4 focus:ring-accent/15"
                />
                <p className="mt-1 text-xs text-muted">
                  Keep it on the same drive: moving is then instant and needs no extra space.
                </p>
              </div>
            )}
          </StepCard>

          <StepCard
            id="step-scan"
            n={2}
            title="Scan & review"
            hint="Reads the drive and makes an Excel plan. Nothing is moved yet."
            state={steps[1].state}
            lockedText="Choose a drive first."
          >
            <div className="flex flex-wrap gap-2">
              <Button size="lg" disabled={!source || !output || busy} onClick={startScan} icon={<SearchIcon />}>
                {status?.state === "scanning" ? "Scanning…" : hasPlan ? "Scan again" : "Start scan"}
              </Button>
              {hasPlan && (
                <Button
                  size="lg"
                  variant="secondary"
                  disabled={busy}
                  onClick={() => openPath(plan!.plan)}
                  icon={<SheetIcon />}
                >
                  Open Excel plan
                </Button>
              )}
            </div>

            {scan && (
              <div className="mt-5 space-y-4">
                {scan.unknown > 0 ? (
                  <Notice tone="warn">
                    <b>{scan.unknown}</b> projects have no customer. In the Excel plan, type the customer in the{" "}
                    <b>yellow rows</b> (or leave them as &quot;Unknown Customer&quot;), then <b>save and close</b> Excel.
                  </Notice>
                ) : (
                  <Notice tone="ok">Every project has a customer.</Notice>
                )}
                <ScanSummary result={scan} />
              </div>
            )}
            {!scan && hasPlan && !busy && (
              <p className="mt-4 text-sm text-muted">
                A plan from an earlier scan is ready ({plan?.rows ?? "?"} items). Review it in Excel, or scan again.
              </p>
            )}
          </StepCard>

          <StepCard
            id="step-sort"
            n={3}
            title="Sort"
            hint="Moves everything as written in the Excel plan."
            state={steps[2].state}
            lockedText="Run a scan first."
          >
            {plan?.locked && (
              <div className="mb-3">
                <Notice tone="warn">The Excel plan is open. Save and close it before sorting.</Notice>
              </div>
            )}
            <div className="flex flex-wrap items-center gap-3">
              <Button
                size="lg"
                disabled={!hasPlan || plan?.locked || busy || !plan?.to_move}
                onClick={() => setConfirm("sort")}
                icon={<SortIcon />}
              >
                {status?.state === "sorting" ? "Sorting…" : `Sort ${plan?.to_move ?? 0} items`}
              </Button>
              {!!plan?.unknown && (
                <span className="text-sm text-warn">{plan.unknown} still go to &quot;Unknown Customer&quot;</span>
              )}
            </div>
            {sorted && (
              <div className="mt-4">
                <Notice tone={sorted.failed ? "warn" : "ok"}>
                  Moved <b>{sorted.moved}</b> · skipped {sorted.skipped} · failed {sorted.failed}. The Status column in
                  the Excel plan shows the result of each row.
                </Notice>
              </div>
            )}
          </StepCard>

          <StepCard
            id="step-finish"
            n={4}
            title="Check & finish"
            hint="Look at the sorted folder. Then finish, or undo everything."
            state={steps[3].state}
            lockedText="Available after a sort."
          >
            <div className="grid gap-3 sm:grid-cols-3">
              <ActionTile
                icon={<FolderIcon />}
                title="Check"
                text="Open the sorted folder in Windows."
                action={
                  <Button variant="secondary" disabled={!hasSorted} onClick={() => openPath(output)}>
                    Open folder
                  </Button>
                }
              />
              <ActionTile
                icon={<BroomIcon />}
                title="Done"
                text="Remove old folders that are now empty."
                action={
                  <Button variant="success" disabled={!hasSorted || busy} onClick={() => setConfirm("cleanup")}>
                    {status?.state === "cleaning" ? "Finishing…" : "Finish"}
                  </Button>
                }
              />
              <ActionTile
                icon={<UndoIcon />}
                title="Undo"
                text="Put everything back where it was."
                action={
                  <Button variant="danger" disabled={!hasSorted || busy} onClick={() => setConfirm("undo")}>
                    {status?.state === "undoing" ? "Undoing…" : "Undo"}
                  </Button>
                }
              />
            </div>
            {cleaned && (
              <div className="mt-4">
                <Notice tone="ok">
                  Removed <b>{cleaned.removed}</b> empty old folders. {cleaned.kept} were kept because they still have
                  files. Undo still works.
                </Notice>
              </div>
            )}
            {undone && (
              <div className="mt-4 space-y-2">
                <Notice tone={undone.failed || undone.skipped ? "warn" : "ok"}>
                  Put back <b>{undone.restored}</b> items · skipped {undone.skipped} · failed {undone.failed}.
                </Notice>
                {undone.problems?.length > 0 && (
                  <ul className="space-y-1 text-xs text-muted">
                    {undone.problems.map((p) => (
                      <li key={p} className="break-all">
                        {p}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </StepCard>
        </main>
      </div>

      {/* Live task bar */}
      {busy && status && (
        <div className="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-card/95 shadow-[0_-4px_20px_rgba(0,0,0,0.06)] backdrop-blur">
          <div className="mx-auto max-w-6xl space-y-2 px-4 py-3">
            <div className="flex items-baseline justify-between gap-3 text-sm">
              <span className="font-medium">{TASK_LABEL[status.state]}…</span>
              <span className="shrink-0 tabular-nums text-muted">
                {status.total ? `${status.done} / ${status.total}` : `${status.done.toLocaleString()} files read`}
              </span>
            </div>
            <ProgressBar done={status.done} total={status.total} />
            <p className="truncate text-xs text-muted" title={status.current}>
              {status.current || "Starting…"}
            </p>
          </div>
        </div>
      )}

      {/* Confirm dialog */}
      {confirm && (
        <div
          className="fixed inset-0 z-30 flex items-center justify-center bg-black/40 px-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-md rounded-2xl border border-line bg-card p-6 shadow-2xl">
            <h3 className="text-lg font-semibold">{CONFIRM_TEXT[confirm].title}</h3>
            <p className="mt-2 text-sm text-muted">
              {confirm === "sort" &&
                `${plan?.to_move ?? 0} items will be moved into ${output}. Nothing will be deleted, and you can undo this later.`}
              {confirm === "undo" && "Every item moved by the last sort will go back to its original place."}
              {confirm === "cleanup" &&
                `Old folders in ${plan?.source ?? "the scanned folder"} that are now empty will be removed. Folders that still have any file are kept.`}
            </p>
            <div className="mt-6 flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setConfirm(null)}>
                Cancel
              </Button>
              <Button
                variant={confirm === "undo" ? "danger" : confirm === "cleanup" ? "success" : "primary"}
                onClick={() => {
                  const action = confirm;
                  setConfirm(null);
                  setUndone(null);
                  setCleaned(null);
                  if (action === "sort") setSorted(null);
                  run(() => api[action](output));
                }}
              >
                {CONFIRM_TEXT[confirm].button}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function StatusPill({ status }: { status: Status | null }) {
  const busy = status && BUSY.includes(status.state);
  const label = !status ? "Connecting…" : busy ? TASK_LABEL[status.state] : status.state === "error" ? "Error" : "Ready";
  const dot = !status ? "bg-muted" : busy ? "bg-accent animate-pulse" : status.state === "error" ? "bg-danger" : "bg-ok";
  return (
    <span className="inline-flex shrink-0 items-center gap-2 rounded-full border border-line bg-card px-3 py-1 text-xs font-medium">
      <span className={`h-2 w-2 rounded-full ${dot}`} />
      {label}
    </span>
  );
}

function ActionTile({
  icon,
  title,
  text,
  action,
}: {
  icon: ReactNode;
  title: string;
  text: string;
  action: ReactNode;
}) {
  return (
    <div className="flex flex-col rounded-xl border border-line p-4">
      <div className="flex items-center gap-2 font-medium">
        <span className="text-accent">{icon}</span>
        {title}
      </div>
      <p className="mt-1 mb-4 flex-1 text-sm text-muted">{text}</p>
      {action}
    </div>
  );
}

function LayoutPreview() {
  const rows: [number, string, boolean?][] = [
    [0, "Sorted"],
    [1, "2024"],
    [2, "Big Kid"],
    [3, "06-June"],
    [4, "Project folder", true],
    [2, "Velocity Sports"],
    [2, "Other"],
    [3, "Practice"],
  ];
  return (
    <ul className="space-y-1 font-mono text-xs">
      {rows.map(([depth, name, leaf], i) => (
        <li key={i} className="flex items-center gap-1.5" style={{ paddingLeft: depth * 12 }}>
          <FolderIcon width={13} height={13} className={leaf ? "text-ok" : "text-accent"} />
          <span className={leaf ? "text-ok" : ""}>{name}</span>
        </li>
      ))}
    </ul>
  );
}
