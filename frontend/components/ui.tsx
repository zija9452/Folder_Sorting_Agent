// Shared building blocks for the page.
import type { ReactNode } from "react";
import { AlertIcon, CheckIcon, CloseIcon } from "./icons";

export type StepState = "done" | "active" | "locked";

export function StepCard({
  id,
  n,
  title,
  hint,
  state,
  lockedText,
  children,
}: {
  id: string;
  n: number;
  title: string;
  hint: string;
  state: StepState;
  lockedText?: string;
  children: ReactNode;
}) {
  return (
    <section
      id={id}
      className={`scroll-mt-6 rounded-2xl border bg-card p-5 shadow-sm transition sm:p-6 ${
        state === "active" ? "border-accent/50 ring-4 ring-accent/10" : "border-line"
      }`}
    >
      <div className="mb-4 flex items-start gap-3">
        <StepBadge n={n} state={state} />
        <div className="min-w-0">
          <h2 className="text-lg font-semibold leading-7">{title}</h2>
          <p className="text-sm text-muted">{hint}</p>
        </div>
      </div>
      {state === "locked" && lockedText ? (
        <p className="rounded-lg border border-dashed border-line px-4 py-3 text-sm text-muted">{lockedText}</p>
      ) : (
        children
      )}
    </section>
  );
}

export function StepBadge({ n, state }: { n: number; state: StepState }) {
  const style = {
    done: "bg-ok text-white",
    active: "bg-accent text-white",
    locked: "bg-line text-muted",
  }[state];
  return (
    <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sm font-semibold ${style}`}>
      {state === "done" ? <CheckIcon width={16} height={16} strokeWidth={3} /> : n}
    </span>
  );
}

type BtnProps = {
  children: ReactNode;
  onClick?: () => void;
  disabled?: boolean;
  variant?: "primary" | "secondary" | "danger" | "success";
  icon?: ReactNode;
  size?: "md" | "lg";
};

export function Button({ children, onClick, disabled, variant = "primary", icon, size = "md" }: BtnProps) {
  const styles = {
    primary: "bg-accent text-white shadow-sm hover:brightness-110",
    success: "bg-ok text-white shadow-sm hover:brightness-110",
    secondary: "border border-line bg-card hover:border-accent hover:text-accent",
    danger: "border border-line bg-card text-danger hover:border-danger",
  }[variant];
  const sizes = size === "lg" ? "px-5 py-2.5 text-base" : "px-4 py-2 text-sm";
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 rounded-lg font-medium transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-40 ${sizes} ${styles}`}
    >
      {icon}
      {children}
    </button>
  );
}

export function Stat({
  label,
  value,
  tone,
  icon,
}: {
  label: string;
  value: ReactNode;
  tone?: "warn" | "ok";
  icon?: ReactNode;
}) {
  const color = tone === "warn" ? "text-warn" : tone === "ok" ? "text-ok" : "text-text";
  const bg = tone === "warn" ? "bg-warn-soft" : "bg-bg";
  return (
    <div className={`rounded-xl p-4 ${bg}`}>
      <div className="flex items-center gap-2 text-xs font-medium text-muted">
        {icon}
        {label}
      </div>
      <div className={`mt-1 text-2xl font-semibold tabular-nums ${color}`}>{value}</div>
    </div>
  );
}

export function Notice({
  children,
  tone = "info",
  onClose,
}: {
  children: ReactNode;
  tone?: "info" | "warn" | "ok" | "error";
  onClose?: () => void;
}) {
  const styles = {
    info: "bg-accent-soft border-accent/30",
    warn: "bg-warn-soft border-warn/30",
    ok: "bg-ok-soft border-ok/30",
    error: "bg-warn-soft border-danger/40 text-danger",
  }[tone];
  return (
    <div className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${styles}`} role="status">
      {(tone === "warn" || tone === "error") && <AlertIcon className="mt-0.5 shrink-0" />}
      {tone === "ok" && <CheckIcon className="mt-0.5 shrink-0 text-ok" />}
      <div className="min-w-0 flex-1">{children}</div>
      {onClose && (
        <button type="button" onClick={onClose} aria-label="Dismiss" className="shrink-0 opacity-60 hover:opacity-100">
          <CloseIcon />
        </button>
      )}
    </div>
  );
}

export function ProgressBar({ done, total }: { done: number; total: number }) {
  const pct = total > 0 ? Math.min(100, Math.round((done / total) * 100)) : null;
  return (
    <div className="h-2 overflow-hidden rounded-full bg-line">
      <div
        className={`h-full rounded-full bg-accent transition-all ${pct === null ? "w-1/3 animate-pulse" : ""}`}
        style={pct === null ? undefined : { width: `${pct}%` }}
      />
    </div>
  );
}
