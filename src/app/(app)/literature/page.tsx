import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Input, Label, Select, Textarea } from "@/components/ui/Form";
import { Button, LinkButton } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/Empty";
import { Notice } from "@/components/ui/Notice";
import { addLiteratureItem, deleteLiteratureItem } from "./actions";
import { BookOpen, Download, X } from "lucide-react";
import { AI_VERIFICATION_NOTICE } from "@/lib/constants";

export default async function LiteraturePage({
  searchParams,
}: {
  searchParams: Promise<{ groupBy?: string }>;
}) {
  const user = await requireUser();
  const sp = await searchParams;

  const [items, projects] = await Promise.all([
    db.literatureItem.findMany({ where: { userId: user.id }, orderBy: { createdAt: "desc" } }),
    db.researchProject.findMany({ where: { leaderId: user.id }, select: { id: true, title: true } }),
  ]);

  const groupBy = sp.groupBy || "theory";
  const groups = items.reduce<Record<string, number>>((acc, i) => {
    const key = (i[groupBy as "theory" | "method" | "country"] || "Not specified") as string;
    acc[key] = (acc[key] ?? 0) + 1;
    return acc;
  }, {});

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
            <BookOpen className="h-6 w-6" />
          </div>
          <div>
            <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Literature Review Workspace</h1>
            <p className="mt-0.5 text-sm text-slate-500">{items.length} article(s) recorded across your literature matrix.</p>
          </div>
        </div>
        <LinkButton href="/literature/export" variant="secondary" size="sm">
          <Download className="h-4 w-4" /> Export CSV
        </LinkButton>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Add Article</CardTitle>
        </CardHeader>
        <CardContent>
          <form action={addLiteratureItem} className="grid gap-3 sm:grid-cols-3">
            {projects.length > 0 ? (
              <div className="sm:col-span-3">
                <Label htmlFor="projectId">Link to project (optional)</Label>
                <Select name="projectId" id="projectId" defaultValue="">
                  <option value="">Unassigned</option>
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.title}
                    </option>
                  ))}
                </Select>
              </div>
            ) : null}
            <Input name="articleTitle" placeholder="Article title" required className="sm:col-span-3" />
            <Input name="authors" placeholder="Authors" />
            <Input name="year" type="number" placeholder="Year" />
            <Input name="journal" placeholder="Journal" />
            <Input name="doi" placeholder="DOI" />
            <Input name="theory" placeholder="Theory" />
            <Input name="method" placeholder="Method" />
            <Input name="variables" placeholder="Variables" />
            <Input name="sample" placeholder="Sample" />
            <Input name="country" placeholder="Country" />
            <Textarea name="objective" placeholder="Research objective" rows={2} className="sm:col-span-3" />
            <Textarea name="findings" placeholder="Findings" rows={2} className="sm:col-span-3" />
            <Textarea name="limitations" placeholder="Limitations" rows={2} className="sm:col-span-3" />
            <Textarea name="gaps" placeholder="Research gaps" rows={2} className="sm:col-span-3" />
            <Button type="submit" className="sm:col-span-3 sm:w-fit">
              Add to Matrix
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>AI Literature Synthesis</CardTitle>
          <form action="/literature" method="get">
            <Select name="groupBy" defaultValue={groupBy}>
              <option value="theory">By Theory</option>
              <option value="method">By Method</option>
              <option value="country">By Country</option>
            </Select>
          </form>
        </CardHeader>
        <CardContent>
          {Object.keys(groups).length === 0 ? (
            <EmptyState title="Add articles to see synthesis" />
          ) : (
            <div className="flex flex-wrap gap-2">
              {Object.entries(groups)
                .sort((a, b) => b[1] - a[1])
                .map(([k, v]) => (
                  <span key={k} className="rounded-full bg-royal-600/10 px-3 py-1 text-xs text-royal-600">
                    {k} · {v}
                  </span>
                ))}
            </div>
          )}
          <Notice tone="verify" className="mt-4">
            {AI_VERIFICATION_NOTICE}
          </Notice>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Literature Matrix</CardTitle>
          <CardDescription>Combined literature, theory, variable, methodology, findings and gap matrix.</CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          {items.length === 0 ? (
            <EmptyState title="No literature recorded yet" />
          ) : (
            <table className="w-full min-w-[1100px] text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-left text-slate-500">
                  {["Title", "Authors", "Year", "Journal", "Theory", "Method", "Variables", "Country", "Findings", "Limitations", "Gaps", ""].map((h) => (
                    <th key={h} className="py-2 pr-3">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {items.map((i) => (
                  <tr key={i.id} className="border-b border-slate-100 align-top">
                    <td className="py-2 pr-3 font-medium text-navy-950 max-w-[180px]">{i.articleTitle}</td>
                    <td className="py-2 pr-3">{i.authors}</td>
                    <td className="py-2 pr-3">{i.year}</td>
                    <td className="py-2 pr-3">{i.journal}</td>
                    <td className="py-2 pr-3">{i.theory}</td>
                    <td className="py-2 pr-3">{i.method}</td>
                    <td className="py-2 pr-3">{i.variables}</td>
                    <td className="py-2 pr-3">{i.country}</td>
                    <td className="py-2 pr-3 max-w-[180px]">{i.findings}</td>
                    <td className="py-2 pr-3 max-w-[180px]">{i.limitations}</td>
                    <td className="py-2 pr-3 max-w-[180px]">{i.gaps}</td>
                    <td className="py-2 pr-3">
                      <form action={deleteLiteratureItem}>
                        <input type="hidden" name="id" value={i.id} />
                        <button type="submit" className="text-slate-300 hover:text-danger-600">
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </form>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
