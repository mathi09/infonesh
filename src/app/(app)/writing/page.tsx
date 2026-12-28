import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Label, Select } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { createDocument } from "./actions";
import { PenTool } from "lucide-react";
import Link from "next/link";

const WRITING_SECTIONS = [
  "Abstract", "Introduction", "Problem Statement", "Literature Review", "Hypothesis Development",
  "Methodology", "Results", "Discussion", "Implications", "Conclusion", "Limitations", "Future Research",
];

export default async function WritingPage() {
  const user = await requireUser();
  const [documents, projects] = await Promise.all([
    db.writingDocument.findMany({ where: { userId: user.id }, orderBy: { updatedAt: "desc" } }),
    db.researchProject.findMany({ where: { leaderId: user.id }, select: { id: true, title: true } }),
  ]);

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
          <PenTool className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Academic Writing Workspace</h1>
          <p className="mt-0.5 text-sm text-slate-500">Draft manuscript sections with paragraph quality feedback and integrity checks.</p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>New Document</CardTitle>
        </CardHeader>
        <CardContent>
          <form action={createDocument} className="grid gap-3 sm:grid-cols-4">
            <div className="sm:col-span-2">
              <Label htmlFor="title">Title</Label>
              <Input id="title" name="title" required placeholder="e.g. Introduction — AI Adoption Paper" />
            </div>
            <div>
              <Label htmlFor="section">Section</Label>
              <Select id="section" name="section">
                {WRITING_SECTIONS.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </Select>
            </div>
            {projects.length > 0 ? (
              <div>
                <Label htmlFor="projectId">Project (optional)</Label>
                <Select id="projectId" name="projectId" defaultValue="">
                  <option value="">Unassigned</option>
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.title}
                    </option>
                  ))}
                </Select>
              </div>
            ) : null}
            <Button type="submit" className="sm:col-span-4 sm:w-fit">
              Create Document
            </Button>
          </form>
        </CardContent>
      </Card>

      {documents.length === 0 ? (
        <EmptyState title="No writing documents yet" />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {documents.map((d) => (
            <Link key={d.id} href={`/writing/${d.id}`}>
              <Card className="h-full p-4 hover:border-royal-400">
                <div className="flex items-center justify-between">
                  <Badge tone="royal">{d.section}</Badge>
                  {d.qualityScore !== null ? <Badge tone={d.qualityScore >= 70 ? "success" : d.qualityScore >= 40 ? "warning" : "danger"}>{d.qualityScore}/100</Badge> : null}
                </div>
                <h3 className="mt-2 text-sm font-semibold text-navy-950">{d.title}</h3>
                <p className="mt-1 line-clamp-2 text-xs text-slate-500">{d.content || "No content yet."}</p>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
