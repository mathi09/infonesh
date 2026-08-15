import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { notFound } from "next/navigation";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Textarea } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Notice } from "@/components/ui/Notice";
import { updateContent, updateChecklist } from "../actions";
import { analyzeParagraph } from "@/lib/heuristics/writingQuality";
import { CheckCircle2, XCircle } from "lucide-react";
import { AI_VERIFICATION_NOTICE } from "@/lib/constants";

const CHECKLIST_ITEMS: { key: string; label: string }[] = [
  { key: "referencesVerified", label: "References verified against original sources" },
  { key: "dataVerified", label: "Data verified" },
  { key: "quotationsVerified", label: "Quotations verified" },
  { key: "statisticalResultsChecked", label: "Statistical results checked" },
  { key: "aiClaimsChecked", label: "AI-generated claims checked" },
  { key: "journalGuidelinesReviewed", label: "Journal guidelines reviewed" },
  { key: "aiDisclosureCompleted", label: "AI disclosure completed where required" },
];

export default async function WritingDocumentPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const { id } = await params;

  const doc = await db.writingDocument.findFirst({ where: { id, userId: user.id } });
  if (!doc) notFound();

  const quality = analyzeParagraph(doc.content);
  const checklist: Record<string, boolean> = doc.integrityChecklist ? JSON.parse(doc.integrityChecklist) : {};

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <Badge tone="royal">{doc.section}</Badge>
        <h1 className="mt-2 font-serif-heading text-2xl font-semibold text-navy-950">{doc.title}</h1>
      </div>

      <Card>
        <CardContent className="pt-5">
          <form action={updateContent} className="space-y-3">
            <input type="hidden" name="id" value={doc.id} />
            <Textarea name="content" rows={14} defaultValue={doc.content} placeholder="Write your section here…" />
            <Button type="submit">Save &amp; Check Paragraph Quality</Button>
          </form>
        </CardContent>
      </Card>

      {doc.content ? (
        <Card>
          <CardHeader>
            <CardTitle>Paragraph Quality Score</CardTitle>
            <CardDescription>Based on the last saved content.</CardDescription>
          </CardHeader>
          <CardContent>
            <p className="text-3xl font-semibold text-royal-600">{quality.score}/100</p>
            <div className="mt-3 space-y-1.5">
              {quality.checks.map((c) => (
                <div key={c.label} className="flex items-start gap-2 text-xs">
                  {c.passed ? <CheckCircle2 className="h-4 w-4 shrink-0 text-success-600" /> : <XCircle className="h-4 w-4 shrink-0 text-slate-300" />}
                  <div>
                    <span className={c.passed ? "text-navy-900" : "text-slate-500"}>{c.label}</span>
                    <p className="text-[10px] text-slate-400">{c.detail}</p>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Academic Integrity Checklist</CardTitle>
        </CardHeader>
        <CardContent>
          <form action={updateChecklist} className="space-y-2">
            <input type="hidden" name="id" value={doc.id} />
            {CHECKLIST_ITEMS.map((item) => (
              <label key={item.key} className="flex items-center gap-2 text-sm text-slate-600">
                <input type="checkbox" name={item.key} defaultChecked={checklist[item.key]} /> {item.label}
              </label>
            ))}
            <Button type="submit" variant="secondary" size="sm" className="mt-2">
              Save Checklist
            </Button>
          </form>
        </CardContent>
      </Card>

      <Notice tone="verify">{AI_VERIFICATION_NOTICE}</Notice>
    </div>
  );
}
