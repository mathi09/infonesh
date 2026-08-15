import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { PrintButton } from "@/components/ui/PrintButton";
import { LinkButton } from "@/components/ui/Button";
import { ROLE_LABELS, PROJECT_STATUS_LABELS, type Role } from "@/lib/constants";
import { FileBarChart } from "lucide-react";

export default async function ReportsPage() {
  const user = await requireUser();
  const role = user.role as Role;
  const isAdmin = ["FACULTY_ADMIN", "UNIVERSITY_ADMIN", "SYSTEM_ADMIN"].includes(role);
  const thisYear = new Date().getFullYear();

  const [projects, publications, grants, supervision, impact] = await Promise.all([
    db.researchProject.findMany({ where: { OR: [{ leaderId: user.id }, { members: { some: { userId: user.id } } }] } }),
    db.publication.findMany({ where: { authors: { some: { userId: user.id } } } }),
    db.grant.findMany({ where: { OR: [{ piId: user.id }, { members: { some: { userId: user.id } } }] } }),
    db.supervision.findMany({ where: { supervisorId: user.id }, include: { student: { include: { profile: true } } } }),
    db.impactRecord.findMany({ where: { userId: user.id } }),
  ]);

  const grantValue = grants.reduce((s, g) => s + (g.amountReceived ?? 0), 0);
  const scopusPubs = publications.filter((p) => p.indexing === "SCOPUS").length;

  return (
    <div className="max-w-4xl space-y-6">
      <div className="flex items-center justify-between print:hidden">
        <div className="flex items-center gap-3">
          <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
            <FileBarChart className="h-6 w-6" />
          </div>
          <div>
            <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Individual Research Report</h1>
            <p className="mt-0.5 text-sm text-slate-500">Generated {new Date().toLocaleDateString()}</p>
          </div>
        </div>
        <div className="flex gap-2">
          {isAdmin ? <LinkButton href="/university" variant="secondary" size="sm">View University Report</LinkButton> : null}
          <PrintButton />
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>{user.profile?.fullName ?? user.email}</CardTitle>
          <p className="text-xs text-slate-500">{ROLE_LABELS[role]} · {user.profile?.position ?? "—"}</p>
        </CardHeader>
        <CardContent className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <Stat label="Research Projects" value={projects.length} />
          <Stat label="Publications" value={publications.length} />
          <Stat label="Scopus Publications" value={scopusPubs} />
          <Stat label={`Grant Value (${thisYear})`} value={`RM ${grantValue.toLocaleString()}`} />
          <Stat label="Students Supervised" value={supervision.length} />
          <Stat label="Recorded Impact" value={impact.length} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Research Projects</CardTitle>
        </CardHeader>
        <CardContent className="space-y-1.5">
          {projects.map((p) => (
            <div key={p.id} className="flex items-center justify-between border-b border-slate-100 py-1.5 text-sm">
              <span className="text-navy-900">{p.title}</span>
              <Badge tone="royal">{PROJECT_STATUS_LABELS[p.status] ?? p.status}</Badge>
            </div>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Publications</CardTitle>
        </CardHeader>
        <CardContent className="space-y-1.5">
          {publications.map((p) => (
            <div key={p.id} className="border-b border-slate-100 py-1.5 text-sm text-navy-900">
              {p.title} {p.journalName ? `— ${p.journalName}` : ""} {p.year ? `(${p.year})` : ""}
            </div>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Grants</CardTitle>
        </CardHeader>
        <CardContent className="space-y-1.5">
          {grants.map((g) => (
            <div key={g.id} className="flex items-center justify-between border-b border-slate-100 py-1.5 text-sm">
              <span className="text-navy-900">{g.title} — {g.fundingAgency}</span>
              <Badge tone="slate">{g.status}</Badge>
            </div>
          ))}
        </CardContent>
      </Card>

      {supervision.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>Postgraduate Supervision</CardTitle>
          </CardHeader>
          <CardContent className="space-y-1.5">
            {supervision.map((s) => (
              <div key={s.id} className="text-sm text-navy-900">
                {s.student.profile?.fullName ?? s.student.email} — {s.programme} ({s.stage})
              </div>
            ))}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div>
      <p className="text-xs text-slate-500">{label}</p>
      <p className="text-lg font-semibold text-navy-950">{value}</p>
    </div>
  );
}
