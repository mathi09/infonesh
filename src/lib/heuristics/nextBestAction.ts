import { db } from "@/lib/db";
import { PROJECT_STATUS_LABELS } from "@/lib/constants";

export interface RecommendedAction {
  priority: number;
  title: string;
  detail: string;
  href: string;
  tone: "danger" | "warning" | "royal";
}

const DAY_MS = 1000 * 60 * 60 * 24;

export async function getRecommendedActions(userId: string): Promise<RecommendedAction[]> {
  const actions: RecommendedAction[] = [];
  const ninetyDaysAgo = new Date(Date.now() - 90 * DAY_MS);
  const thirtyDaysFromNow = new Date(Date.now() + 30 * DAY_MS);

  const [staleManuscripts, profile, dueMilestones, watchlistAlerts, activeProjectsNoLit, draftFrameworksNoHyp, upcomingDeadlines] =
    await Promise.all([
      db.manuscript.findMany({
        where: {
          correspondingAuthorId: userId,
          status: "DRAFT",
          createdAt: { lt: ninetyDaysAgo },
        },
        select: { id: true, title: true, createdAt: true },
        take: 3,
      }),
      db.profile.findUnique({ where: { userId } }),
      db.milestone.findMany({
        where: {
          project: { OR: [{ leaderId: userId }, { members: { some: { userId } } }] },
          completed: false,
          dueDate: { lte: thirtyDaysFromNow },
        },
        select: { id: true, title: true, dueDate: true, projectId: true },
        orderBy: { dueDate: "asc" },
        take: 3,
      }),
      db.journalWatchlist.findMany({
        where: { userId },
        include: { journal: true },
      }),
      db.researchProject.findMany({
        where: { leaderId: userId, status: { in: ["ACTIVE", "PROPOSAL", "WRITING"] }, literatureItems: { none: {} } },
        select: { id: true, title: true },
        take: 2,
      }),
      db.framework.findMany({
        where: { userId, hypotheses: { none: {} } },
        select: { id: true, name: true, projectId: true },
        take: 2,
      }),
      db.calendarEvent.findMany({
        where: { userId, eventDate: { gte: new Date(), lte: thirtyDaysFromNow } },
        orderBy: { eventDate: "asc" },
        take: 3,
      }),
    ]);

  for (const m of staleManuscripts) {
    const days = Math.floor((Date.now() - m.createdAt.getTime()) / DAY_MS);
    actions.push({
      priority: 1,
      title: `Manuscript "${m.title}" has been in Draft for ${days} days`,
      detail: "Move it forward: complete internal review or set a submission target journal.",
      href: "/manuscripts",
      tone: "danger",
    });
  }

  const discontinuedWatch = watchlistAlerts.filter((w) => w.journal.status === "Inactive");
  if (discontinuedWatch.length > 0) {
    actions.push({
      priority: 1,
      title: `${discontinuedWatch.length} watchlisted journal(s) now show as discontinued/inactive`,
      detail: "Reconsider your target journal before submission or payment.",
      href: "/journals/watchlist",
      tone: "danger",
    });
  }

  for (const ms of dueMilestones) {
    const days = ms.dueDate ? Math.ceil((ms.dueDate.getTime() - Date.now()) / DAY_MS) : null;
    actions.push({
      priority: 2,
      title: `Milestone due: ${ms.title}`,
      detail: days !== null ? `Due in ${days} day(s).` : "No due date set.",
      href: `/projects/${ms.projectId}`,
      tone: "warning",
    });
  }

  for (const p of activeProjectsNoLit) {
    actions.push({
      priority: 2,
      title: `Start the literature matrix for "${p.title}"`,
      detail: `Project is ${PROJECT_STATUS_LABELS["ACTIVE"]} but has no recorded literature yet.`,
      href: "/literature",
      tone: "warning",
    });
  }

  for (const f of draftFrameworksNoHyp) {
    actions.push({
      priority: 3,
      title: `Generate hypotheses for "${f.name}"`,
      detail: "This framework has constructs defined but no hypotheses yet.",
      href: `/research-lab/framework-builder?projectId=${f.projectId}`,
      tone: "royal",
    });
  }

  if (profile && (!profile.orcid || !profile.scopusAuthorId)) {
    actions.push({
      priority: 3,
      title: "Complete your academic identifiers",
      detail: "Add your ORCID and Scopus Author ID to strengthen your academic profile.",
      href: "/profile",
      tone: "royal",
    });
  }

  for (const ev of upcomingDeadlines) {
    const days = Math.ceil((ev.eventDate.getTime() - Date.now()) / DAY_MS);
    actions.push({
      priority: 2,
      title: `${ev.type}: ${ev.title}`,
      detail: `Coming up in ${days} day(s).`,
      href: "/calendar",
      tone: "warning",
    });
  }

  return actions.sort((a, b) => a.priority - b.priority).slice(0, 6);
}
