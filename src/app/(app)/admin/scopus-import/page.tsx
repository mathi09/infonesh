import { requireRole } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { ImportForm } from "./ImportForm";
import { Notice } from "@/components/ui/Notice";
import { Upload } from "lucide-react";

export default async function ScopusImportPage() {
  await requireRole(["SYSTEM_ADMIN"]);
  const history = await db.datasetImport.findMany({ orderBy: { createdAt: "desc" }, take: 10 });

  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
          <Upload className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Scopus Data Import</h1>
          <p className="mt-0.5 text-sm text-slate-500">Upload an updated Scopus Sources export to compare and update the database.</p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Import Updated Dataset</CardTitle>
          <CardDescription>The system reads the file, validates required columns, and compares it against the current database before applying any changes.</CardDescription>
        </CardHeader>
        <CardContent>
          <ImportForm />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Import History</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {history.map((h) => (
            <div key={h.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <span className="text-navy-900">{h.label}</span>
              <span className="text-slate-500">
                +{h.added} added · {h.statusChanged} status changes · {h.createdAt.toLocaleDateString()}
              </span>
            </div>
          ))}
        </CardContent>
      </Card>

      <Notice tone="verify">
        Journal status history is never overwritten — every status change is preserved with the dataset label and date it was
        detected, providing a full audit trail for academic credibility.
      </Notice>
    </div>
  );
}
