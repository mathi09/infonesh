import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Select, Textarea } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { addImpactRecord, linkSdg, addIpRecord, addConsultancy } from "./actions";
import { IP_STATUSES, SDGS } from "@/lib/constants";
import { Trophy } from "lucide-react";

const IMPACT_TYPES = ["Citation", "Policy", "Industry Adoption", "Community", "Consultancy", "Commercialisation", "Patent", "Media", "Award"];

export default async function ImpactPage() {
  const user = await requireUser();
  const [records, projects, sdgLinks, ipRecords, consultancies] = await Promise.all([
    db.impactRecord.findMany({ where: { userId: user.id }, orderBy: { createdAt: "desc" } }),
    db.researchProject.findMany({ where: { leaderId: user.id }, select: { id: true, title: true } }),
    db.sdgLink.findMany({ where: { project: { leaderId: user.id } } }),
    db.intellectualProperty.findMany({ where: { userId: user.id }, orderBy: { createdAt: "desc" } }),
    db.consultancy.findMany({ where: { userId: user.id }, orderBy: { createdAt: "desc" } }),
  ]);

  const linkedSdgNumbers = new Set(sdgLinks.map((s) => s.sdgNumber));

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-gold-500/15 p-2.5 text-gold-500">
          <Trophy className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Research Impact</h1>
          <p className="mt-0.5 text-sm text-slate-500">Impact goes beyond citations — policy, industry, community, IP and commercialisation.</p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Record Impact</CardTitle>
        </CardHeader>
        <CardContent>
          <form action={addImpactRecord} className="grid gap-3 sm:grid-cols-4">
            <Select name="type">
              {IMPACT_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </Select>
            <Input name="title" placeholder="Title" required className="sm:col-span-2" />
            <Input name="year" type="number" placeholder="Year" />
            <Textarea name="description" placeholder="Description" rows={1} className="sm:col-span-4" />
            <Button type="submit" className="sm:col-span-4 sm:w-fit">
              Add Impact Record
            </Button>
          </form>
        </CardContent>
      </Card>

      {records.length > 0 ? (
        <div className="grid gap-2 sm:grid-cols-2">
          {records.map((r) => (
            <Card key={r.id} className="p-3">
              <Badge tone="gold">{r.type}</Badge>
              <p className="mt-1 text-sm font-medium text-navy-950">{r.title}</p>
              <p className="text-xs text-slate-500">{r.description} {r.year ? `· ${r.year}` : ""}</p>
            </Card>
          ))}
        </div>
      ) : (
        <EmptyState title="No impact records yet" />
      )}

      <Card>
        <CardHeader>
          <CardTitle>SDG Research Mapping</CardTitle>
        </CardHeader>
        <CardContent>
          {projects.length === 0 ? (
            <EmptyState title="Create a research project first" />
          ) : (
            <form action={linkSdg} className="flex flex-wrap items-end gap-2">
              <Select name="projectId" defaultValue={projects[0]?.id}>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                  </option>
                ))}
              </Select>
              <Select name="sdgNumber" defaultValue="1">
                {SDGS.map((s) => (
                  <option key={s.number} value={s.number}>
                    SDG {s.number}: {s.title}
                  </option>
                ))}
              </Select>
              <Button type="submit" size="sm" variant="secondary">
                Link SDG
              </Button>
            </form>
          )}
          <div className="mt-4 flex flex-wrap gap-1.5">
            {SDGS.map((s) => (
              <Badge key={s.number} tone={linkedSdgNumbers.has(s.number) ? "success" : "slate"}>
                SDG {s.number}
              </Badge>
            ))}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Intellectual Property</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {ipRecords.map((ip) => (
              <div key={ip.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs">
                <span>{ip.title} <span className="text-slate-400">({ip.type})</span></span>
                <Badge tone="royal">{ip.status}</Badge>
              </div>
            ))}
            <form action={addIpRecord} className="grid grid-cols-3 gap-2 pt-2">
              <Input name="title" placeholder="Title" required className="col-span-3" />
              <Select name="type">
                <option>Patent</option>
                <option>Copyright</option>
                <option>Trademark</option>
                <option>Industrial Design</option>
                <option>Software</option>
              </Select>
              <Select name="status">
                {IP_STATUSES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </Select>
              <Button type="submit" size="sm" variant="secondary">
                Add
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Consultancy & Industry Engagement</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {consultancies.map((c) => (
              <div key={c.id} className="rounded-lg border border-slate-200 px-3 py-2 text-xs">
                <p className="font-medium text-navy-950">{c.projectTitle}</p>
                <p className="text-slate-500">{c.organisation} {c.value ? `· RM ${c.value.toLocaleString()}` : ""}</p>
              </div>
            ))}
            <form action={addConsultancy} className="grid grid-cols-2 gap-2 pt-2">
              <Input name="projectTitle" placeholder="Project title" required className="col-span-2" />
              <Input name="organisation" placeholder="Organisation" required />
              <Input name="industry" placeholder="Industry" />
              <Input name="value" type="number" placeholder="Value (RM)" />
              <Button type="submit" size="sm" variant="secondary">
                Add
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
