"use client";

import { useId, type ReactNode } from "react";

/** The narrow card used by the sign-in, registration and password pages. */
export function AuthCard({ title, children, footer }: { title: string; children: ReactNode; footer?: ReactNode }) {
  return (
    <section className="mx-auto mt-6 max-w-md space-y-4">
      <div className="card space-y-4">
        <h1 className="text-2xl font-semibold">{title}</h1>
        {children}
      </div>
      {footer && <div className="space-y-1 text-center text-sm text-stone-600">{footer}</div>}
    </section>
  );
}

export function TextField({
  label,
  type = "text",
  value,
  onChange,
  autoComplete,
  hint,
  required = true,
}: {
  label: string;
  type?: string;
  value: string;
  onChange: (v: string) => void;
  autoComplete?: string;
  hint?: string;
  required?: boolean;
}) {
  const id = useId();
  return (
    <div className="space-y-1 text-sm">
      <label htmlFor={id} className="block font-medium text-stone-700">
        {label}
      </label>
      <input
        id={id}
        className="input w-full"
        type={type}
        value={value}
        required={required}
        autoComplete={autoComplete}
        aria-describedby={hint ? `${id}-hint` : undefined}
        onChange={(e) => onChange(e.target.value)}
      />
      {hint && (
        <p id={`${id}-hint`} className="text-xs text-stone-500">
          {hint}
        </p>
      )}
    </div>
  );
}

export function FormMessage({ kind, children }: { kind: "error" | "ok" | "info"; children: ReactNode }) {
  const cls =
    kind === "error"
      ? "border-red-200 bg-red-50 text-red-800"
      : kind === "ok"
        ? "border-emerald-200 bg-emerald-50 text-emerald-900"
        : "border-stone-200 bg-stone-50 text-stone-700";
  return (
    <p role={kind === "error" ? "alert" : "status"} className={`rounded border px-3 py-2 text-sm ${cls}`}>
      {children}
    </p>
  );
}
