import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { addPublication, deletePublication } from "./actions";
import { PUBLICATION_TYPES, PUBLICATION_TYPE_LABELS, INDEXING_TYPES } from "@/lib/constants";
import { FileStack, X } from "lucide-react";

export default async function PublicationsPage() {
  const user = await requireUser();
  const publications = await db.publication.findMany({
    where: { authors: { some: { userId: user.id } } },
    orderBy: { year: "desc" },
  });

  const scopusCount = publications.filter((p) => p.indexing === "SCOPUS").length;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
          <FileStack className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Publication Portfolio</h1>
          <p className="mt-0.5 text-sm text-slate-500">{publications.length} publication(s) &middot; {scopusCount} Scopus-indexed</p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Add Publication</CardTitle>
        </CardHeader>
        <CardContent>
          <form action={addPublication} className="grid gap-3 sm:grid-cols-3">
            <Input name="title" placeholder="Publication title" required className="sm:col-span-3" />
            <Select name="type">
              {PUBLICATION_TYPES.map((t) => (
                <option key={t} value={t}>
                  {PUBLICATION_TYPE_LABELS[t]}
                </option>
              ))}
            </Select>
            <Select name="indexing">
              {INDEXING_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t.replace("_", " ")}
                </option>
              ))}
            </Select>
            <Input name="journalName" placeholder="Journal / Outlet" />
            <Input name="year" type="number" placeholder="Year" />
            <Input name="doi" placeholder="DOI" />
            <Input name="citations" type="number" placeholder="Citation count" />
            <Button type="submit" className="sm:col-span-3 sm:w-fit">
              Add Publication
            </Button>
          </form>
        </CardContent>
      </Card>

      {publications.length === 0 ? (
        <EmptyState title="No publications recorded yet" />
      ) : (
        <div className="space-y-2">
          {publications.map((p) => (
            <Card key={p.id} className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <p className="text-sm font-medium text-navy-950">{p.title}</p>
                <p className="text-xs text-slate-500">
                  {p.journalName ?? "—"} {p.year ? `· ${p.year}` : ""} · {p.citations} citation(s)
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone="slate">{PUBLICATION_TYPE_LABELS[p.type] ?? p.type}</Badge>
                <Badge tone={p.indexing === "SCOPUS" ? "success" : p.indexing === "WOS" ? "royal" : "slate"}>{p.indexing.replace("_", " ")}</Badge>
                <form action={deletePublication}>
                  <input type="hidden" name="id" value={p.id} />
                  <button type="submit" className="text-slate-300 hover:text-danger-600">
                    <X className="h-4 w-4" />
                  </button>
                </form>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
