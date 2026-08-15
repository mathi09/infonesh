"use client";

import { useActionState } from "react";
import { importScopusFile } from "./actions";
import { Input, Label } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { Badge } from "@/components/ui/Badge";

export function ImportForm() {
  const [state, formAction, pending] = useActionState(importScopusFile, undefined);

  return (
    <div className="space-y-4">
      <form action={formAction} className="space-y-3">
        <div>
          <Label htmlFor="label">Dataset label</Label>
          <Input id="label" name="label" placeholder="e.g. Scopus Sources List imported August 2026" />
        </div>
        <div>
          <Label htmlFor="file">Scopus Sources .xlsx file</Label>
          <Input id="file" name="file" type="file" accept=".xlsx" required />
        </div>
        <Button type="submit" disabled={pending}>
          {pending ? "Processing — this can take a moment for large files…" : "Import & Compare Dataset"}
        </Button>
      </form>

      {state?.error ? <Notice tone="warning">{state.error}</Notice> : null}

      {state?.totalRows !== undefined ? (
        <div className="rounded-lg border border-slate-200 p-4">
          <p className="mb-3 text-sm font-medium text-navy-900">Update Report — {state.label}</p>
          <p className="mb-3 text-xs text-slate-500">Worksheet detected: {state.worksheet} · {state.totalRows.toLocaleString()} rows read</p>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <ReportStat label="Newly Added" value={state.added ?? 0} tone="success" />
            <ReportStat label="Status Changed" value={state.statusChanged ?? 0} tone="warning" />
            <ReportStat label="Publisher Changed" value={state.publisherChanged ?? 0} tone="royal" />
            <ReportStat label="Unchanged" value={state.unchanged ?? 0} tone="slate" />
            <ReportStat label="Missing from New File" value={state.notFoundInNewFile ?? 0} tone="danger" />
          </div>
          <p className="mt-3 text-xs text-slate-400">
            Records missing from the new file are retained with their last known status — nothing is silently deleted.
            Every status change is preserved in journal status history.
          </p>
        </div>
      ) : null}
    </div>
  );
}

function ReportStat({ label, value, tone }: { label: string; value: number; tone: "success" | "warning" | "royal" | "slate" | "danger" }) {
  return (
    <div className="text-center">
      <p className="text-xl font-semibold text-navy-950">{value.toLocaleString()}</p>
      <Badge tone={tone} className="mt-1">
        {label}
      </Badge>
    </div>
  );
}
