const SEVERITY: Record<string, string> = {
  Critical: "bg-red-100 text-red-800",
  Major: "bg-orange-100 text-orange-800",
  Minor: "bg-yellow-100 text-yellow-800",
  Suggestion: "bg-sky-100 text-sky-800",
};

const RESULT: Record<string, string> = {
  pass: "bg-emerald-100 text-emerald-800",
  check: "bg-amber-100 text-amber-800",
  fail: "bg-red-100 text-red-800",
  not_provided: "bg-stone-100 text-stone-600",
  not_applicable: "bg-stone-100 text-stone-500",
};

const STATUS: Record<string, string> = {
  queued: "bg-stone-100 text-stone-700",
  running: "bg-sky-100 text-sky-800",
  done: "bg-emerald-100 text-emerald-800",
  failed: "bg-red-100 text-red-800",
  not_available: "bg-stone-100 text-stone-500",
  not_checked: "bg-stone-100 text-stone-600",
  not_applicable: "bg-stone-100 text-stone-500",
};

export function SeverityChip({ severity, label }: { severity: string; label?: string }) {
  return <span className={`chip ${SEVERITY[severity] ?? "bg-stone-100"}`}>{label ?? severity}</span>;
}

export function ResultChip({ result, label }: { result: string; label: string }) {
  return <span className={`chip ${RESULT[result] ?? "bg-stone-100"}`}>{label}</span>;
}

export function StatusChip({ status, label }: { status: string; label?: string }) {
  return <span className={`chip ${STATUS[status] ?? "bg-stone-100"}`}>{label ?? status}</span>;
}

export function Tag({ children }: { children: React.ReactNode }) {
  return <span className="chip border border-stone-300 bg-white text-stone-600">{children}</span>;
}
