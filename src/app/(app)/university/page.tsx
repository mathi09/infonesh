import { requireRole } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { StatTile } from "@/components/ui/StatTile";
import { BarChartCard, DonutCard, RadarCard } from "@/components/charts/Charts";
import { Users, FolderKanban, FileStack, Wallet, GraduationCap, Trophy, Building2 } from "lucide-react";
import { PROJECT_STATUS_LABELS } from "@/lib/constants";

export default async function UniversityIntelligencePage() {
  await requireRole(["FACULTY_ADMIN", "UNIVERSITY_ADMIN", "SYSTEM_ADMIN"]);

  const [
    totalResearchers,
    activeProjects,
    publications,
    scopusPublications,
    grants,
    collaborations,
    postgradCount,
    impactCount,
    faculties,
    projectsByStatus,
    profiles,
  ] = await Promise.all([
    db.user.count({ where: { role: { in: ["RESEARCHER", "SUPERVISOR", "STUDENT"] } } }),
    db.researchProject.count({ where: { status: { notIn: ["COMPLETED", "ON_HOLD"] } } }),
    db.publication.count(),
    db.publication.count({ where: { indexing: "SCOPUS" } }),
    db.grant.findMany({ select: { amountReceived: true, status: true } }),
    db.collaboration.count({ where: { status: "ACCEPTED" } }),
    db.user.count({ where: { role: "STUDENT" } }),
    db.impactRecord.count(),
    db.faculty.findMany({ include: { _count: { select: { users: true } } } }),
    db.researchProject.groupBy({ by: ["status"], _count: { status: true } }),
    db.profile.findMany({ select: { researchInterests: true, keywords: true } }),
  ]);

  const grantValue = grants.reduce((sum, g) => sum + (g.amountReceived ?? 0), 0);
  const grantPipeline = Object.entries(
    grants.reduce<Record<string, number>>((acc, g) => {
      acc[g.status] = (acc[g.status] ?? 0) + 1;
      return acc;
    }, {})
  ).map(([name, value]) => ({ name, value }));

  const statusDonut = projectsByStatus.map((s) => ({ name: PROJECT_STATUS_LABELS[s.status] ?? s.status, value: s._count.status }));

  const facultyRanking = await Promise.all(
    faculties.map(async (f) => ({
      name: f.name,
      researchers: f._count.users,
      publications: await db.publicationAuthor.count({ where: { user: { facultyId: f.id } } }),
    }))
  );

  const keywordCounts: Record<string, number> = {};
  for (const p of profiles) {
    const kws = [p.researchInterests, p.keywords].filter(Boolean).join(",").split(",");
    for (const kw of kws) {
      const k = kw.trim();
      if (k.length < 3) continue;
      keywordCounts[k] = (keywordCounts[k] ?? 0) + 1;
    }
  }
  const topThemes = Object.entries(keywordCounts)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 8)
    .map(([subject, value]) => ({ subject, value, fullMark: Math.max(...Object.values(keywordCounts), 1) }));

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-navy-900/10 p-2.5 text-navy-900">
          <Building2 className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">University Research Intelligence</h1>
          <p className="mt-0.5 text-sm text-slate-500">Institution-wide research analytics for decision support.</p>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-4">
        <StatTile label="Total Researchers" value={totalResearchers} icon={Users} tone="royal" />
        <StatTile label="Active Research Projects" value={activeProjects} icon={FolderKanban} tone="navy" />
        <StatTile label="Annual Publications" value={publications} icon={FileStack} tone="success" />
        <StatTile label="Scopus Publications" value={scopusPublications} icon={FileStack} tone="gold" />
        <StatTile label="Grant Value (RM)" value={grantValue.toLocaleString()} icon={Wallet} tone="gold" />
        <StatTile label="Research Collaborations" value={collaborations} icon={Users} tone="royal" />
        <StatTile label="Postgraduate Researchers" value={postgradCount} icon={GraduationCap} tone="navy" />
        <StatTile label="Recorded Research Impact" value={impactCount} icon={Trophy} tone="success" />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Faculty Ranking</CardTitle>
            <CardDescription>Decision support, not a simplistic staff ranking.</CardDescription>
          </CardHeader>
          <CardContent>
            {facultyRanking.length === 0 ? (
              <p className="text-sm text-slate-400">No faculties configured yet.</p>
            ) : (
              <BarChartCard data={facultyRanking} dataKey="publications" nameKey="name" />
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Research Project Status</CardTitle>
          </CardHeader>
          <CardContent>
            <DonutCard data={statusDonut} height={220} />
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>University Research Strengths</CardTitle>
            <CardDescription>Derived from researcher-declared interests and keywords.</CardDescription>
          </CardHeader>
          <CardContent>
            {topThemes.length === 0 ? <p className="text-sm text-slate-400">No profile keywords recorded yet.</p> : <RadarCard data={topThemes} />}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Grant Pipeline</CardTitle>
          </CardHeader>
          <CardContent>
            {grantPipeline.length === 0 ? <p className="text-sm text-slate-400">No grants recorded yet.</p> : <BarChartCard data={grantPipeline} dataKey="value" />}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
