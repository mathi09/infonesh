import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { getRecommendedActions } from "@/lib/heuristics/nextBestAction";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { StatTile } from "@/components/ui/StatTile";
import { Badge } from "@/components/ui/Badge";
import { LinkButton } from "@/components/ui/Button";
import { BarChartCard, DonutCard } from "@/components/charts/Charts";
import { EmptyState } from "@/components/ui/Empty";
import {
  FolderKanban,
  FileStack,
  ClipboardList,
  Wallet,
  GraduationCap,
  CalendarClock,
  ArrowUpRight,
  Sparkles,
  Library,
} from "lucide-react";
import { PROJECT_STATUS_LABELS, ROLE_LABELS, type Role } from "@/lib/constants";
import Link from "next/link";

export default async function DashboardPage() {
  const user = await requireUser();
  const role = user.role as Role;
  const isSupervisorLike = ["SUPERVISOR", "FACULTY_ADMIN", "UNIVERSITY_ADMIN", "SYSTEM_ADMIN"].includes(role);

  const yearStart = new Date(new Date().getFullYear(), 0, 1);

  const [
    projects,
    manuscripts,
    activeGrants,
    supervisionCount,
    publicationsThisYear,
    upcomingDeadlines,
    watchlist,
    recommended,
    publicationsByYear,
  ] = await Promise.all([
    db.researchProject.findMany({
      where: { OR: [{ leaderId: user.id }, { members: { some: { userId: user.id } } }] },
      select: { id: true, title: true, status: true, completion: true },
    }),
    db.manuscript.findMany({
      where: { correspondingAuthorId: user.id },
      select: { id: true, title: true, status: true },
    }),
    db.grant.count({ where: { OR: [{ piId: user.id }, { members: { some: { userId: user.id } } }], status: "ACTIVE" } }),
    isSupervisorLike ? db.supervision.count({ where: { supervisorId: user.id } }) : Promise.resolve(0),
    db.publicationAuthor.count({ where: { userId: user.id, publication: { year: yearStart.getFullYear() } } }),
    db.calendarEvent.findMany({
      where: { userId: user.id, eventDate: { gte: new Date() } },
      orderBy: { eventDate: "asc" },
      take: 5,
    }),
    db.journalWatchlist.findMany({ where: { userId: user.id }, include: { journal: true } }),
    getRecommendedActions(user.id),
    db.publicationAuthor.findMany({
      where: { userId: user.id },
      include: { publication: { select: { year: true } } },
    }),
  ]);

  const activeProjects = projects.filter((p) => !["COMPLETED", "ON_HOLD"].includes(p.status));
  const manuscriptsUnderReview = manuscripts.filter((m) =>
    ["SUBMITTED", "EDITOR_REVIEW", "PEER_REVIEW", "MAJOR_REVISION", "MINOR_REVISION"].includes(m.status)
  );

  const pipelineData = [
    { name: "Idea", value: projects.filter((p) => ["IDEA", "PROPOSAL"].includes(p.status)).length },
    { name: "Data", value: projects.filter((p) => p.status === "DATA_COLLECTION").length },
    { name: "Analysis", value: projects.filter((p) => p.status === "ANALYSIS").length },
    { name: "Writing", value: projects.filter((p) => p.status === "WRITING").length },
    { name: "Manuscript", value: manuscripts.filter((m) => ["DRAFT", "INTERNAL_REVIEW", "READY_TO_SUBMIT"].includes(m.status)).length },
    { name: "Submitted", value: manuscriptsUnderReview.length },
    { name: "Published", value: manuscripts.filter((m) => m.status === "PUBLISHED").length },
  ];

  const statusDonut = Object.entries(
    projects.reduce<Record<string, number>>((acc, p) => {
      const label = PROJECT_STATUS_LABELS[p.status] ?? p.status;
      acc[label] = (acc[label] ?? 0) + 1;
      return acc;
    }, {})
  ).map(([name, value]) => ({ name, value }));

  const yearCounts: Record<number, number> = {};
  const thisYear = new Date().getFullYear();
  for (let y = thisYear - 4; y <= thisYear; y++) yearCounts[y] = 0;
  for (const pa of publicationsByYear) {
    const y = pa.publication.year;
    if (y && yearCounts[y] !== undefined) yearCounts[y] += 1;
  }
  const trendData = Object.entries(yearCounts).map(([name, value]) => ({ name, value }));

  const discontinuedWatch = watchlist.filter((w) => w.journal.status === "Inactive");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-royal-600">{ROLE_LABELS[role]}</p>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">
            Welcome back, {user.profile?.fullName?.split(" ")[0] ?? "Researcher"}
          </h1>
        </div>
        <div className="flex gap-2">
          <LinkButton href="/projects/new" variant="primary" size="sm">
            + New Research Project
          </LinkButton>
          <LinkButton href="/mentor" variant="secondary" size="sm">
            <Sparkles className="h-4 w-4" /> Ask AI Mentor
          </LinkButton>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
        <StatTile label="Active Projects" value={activeProjects.length} icon={FolderKanban} tone="royal" />
        <StatTile label="Publications (YTD)" value={publicationsThisYear} icon={FileStack} tone="success" />
        <StatTile label="Manuscripts Under Review" value={manuscriptsUnderReview.length} icon={ClipboardList} tone="warning" />
        <StatTile label="Active Grants" value={activeGrants} icon={Wallet} tone="gold" />
        <StatTile label="Students Supervised" value={supervisionCount} icon={GraduationCap} tone="navy" />
        <StatTile label="Upcoming Deadlines" value={upcomingDeadlines.length} icon={CalendarClock} tone="danger" />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Research Pipeline</CardTitle>
            <CardDescription>Idea → Data → Analysis → Writing → Manuscript → Submitted → Published</CardDescription>
          </CardHeader>
          <CardContent>
            <BarChartCard data={pipelineData} dataKey="value" />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Research Project Status</CardTitle>
          </CardHeader>
          <CardContent>
            {statusDonut.length > 0 ? (
              <DonutCard data={statusDonut} height={200} />
            ) : (
              <EmptyState title="No projects yet" description="Create your first research project to see status distribution." />
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Publication Trend (5 years)</CardTitle>
          </CardHeader>
          <CardContent>
            <BarChartCard data={trendData} dataKey="value" />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Journal Alerts</CardTitle>
              <CardDescription>From your watchlist</CardDescription>
            </div>
            <Link href="/journals/watchlist" className="text-royal-600">
              <ArrowUpRight className="h-4 w-4" />
            </Link>
          </CardHeader>
          <CardContent className="space-y-2">
            {discontinuedWatch.length === 0 ? (
              <EmptyState icon={Library} title="No alerts" description="Watchlisted journals are showing active status." />
            ) : (
              discontinuedWatch.slice(0, 4).map((w) => (
                <div key={w.id} className="flex items-center justify-between rounded-lg border border-danger-100 bg-danger-100/40 px-3 py-2">
                  <span className="truncate text-xs font-medium text-navy-900">{w.journal.title}</span>
                  <Badge tone="danger">Discontinued</Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>AI Recommended Next Actions</CardTitle>
            <CardDescription>Explainable, priority-ranked suggestions based on your current research state.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {recommended.length === 0 ? (
              <EmptyState title="You're all caught up" description="No urgent actions right now. Keep up the momentum." />
            ) : (
              recommended.map((a, i) => (
                <Link
                  key={i}
                  href={a.href}
                  className="flex items-start gap-3 rounded-lg border border-slate-200 px-3 py-2.5 hover:border-royal-400 hover:bg-royal-600/5"
                >
                  <Badge tone={a.tone === "danger" ? "danger" : a.tone === "warning" ? "warning" : "royal"}>
                    Priority {a.priority}
                  </Badge>
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-navy-950">{a.title}</p>
                    <p className="text-xs text-slate-500">{a.detail}</p>
                  </div>
                </Link>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Upcoming Deadlines</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {upcomingDeadlines.length === 0 ? (
              <EmptyState title="No deadlines scheduled" description="Add items to your research calendar." />
            ) : (
              upcomingDeadlines.map((ev) => (
                <div key={ev.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2">
                  <div>
                    <p className="text-xs font-medium text-navy-950">{ev.title}</p>
                    <p className="text-[10px] text-slate-500">{ev.type}</p>
                  </div>
                  <span className="text-xs text-slate-500">{ev.eventDate.toLocaleDateString()}</span>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
