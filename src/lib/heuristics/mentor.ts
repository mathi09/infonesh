import { db } from "@/lib/db";
import { getRecommendedActions } from "./nextBestAction";

export async function answerMentorQuestion(userId: string, question: string): Promise<string> {
  const q = question.toLowerCase();

  const mostRecentProject = await db.researchProject.findFirst({
    where: { OR: [{ leaderId: userId }, { members: { some: { userId } } }] },
    orderBy: { updatedAt: "desc" },
  });

  if (/next|priorit|what should i (do|work)/.test(q)) {
    const actions = await getRecommendedActions(userId);
    if (actions.length === 0) {
      return "You have no urgent flagged items right now. Consider advancing your most recently updated project, or start a new literature search if you're between projects.";
    }
    return `Based on your current research state, your top priorities are:\n${actions
      .slice(0, 3)
      .map((a, i) => `${i + 1}. ${a.title} — ${a.detail}`)
      .join("\n")}`;
  }

  if (/framework|weakness/.test(q)) {
    if (!mostRecentProject) return "You don't have a research project yet — create one first, then build a conceptual framework.";
    const framework = await db.framework.findFirst({ where: { projectId: mostRecentProject.id }, orderBy: { createdAt: "desc" }, include: { hypotheses: true } });
    if (!framework) return `You haven't built a conceptual framework for "${mostRecentProject.title}" yet. Use the Framework Builder to define your IV, DV, and any mediators/moderators.`;
    const constructs: { type: string }[] = JSON.parse(framework.constructs);
    const ivs = constructs.filter((c) => c.type === "IV").length;
    const mediators = constructs.filter((c) => c.type === "Mediator").length;
    const moderators = constructs.filter((c) => c.type === "Moderator").length;
    const observations: string[] = [];
    if (mediators === 0) observations.push("no mediating mechanism is specified — reviewers may see this as a direct-effect-only model with limited theoretical depth");
    if (moderators === 0) observations.push("no boundary condition (moderator) is tested — consider whether the IV–DV relationship might vary by context");
    if (ivs === 1) observations.push("only one independent variable is modelled — a single-predictor model may explain limited variance");
    if (framework.hypotheses.length === 0) observations.push("no hypotheses have been generated yet");
    if (observations.length === 0) return `Your framework for "${mostRecentProject.title}" includes ${ivs} IV(s), ${mediators} mediator(s) and ${moderators} moderator(s) with ${framework.hypotheses.length} hypotheses — structurally reasonable. Focus next on theoretical justification for each path.`;
    return `Reviewing your framework for "${mostRecentProject.title}": ${observations.join("; ")}.`;
  }

  if (/journal/.test(q)) {
    if (!mostRecentProject) return "Create a research project first, then use the AI Journal Matcher with your manuscript title and abstract for ranked, explainable journal suggestions.";
    const watchlistCount = await db.journalWatchlist.count({ where: { userId } });
    return `For "${mostRecentProject.title}", go to Journal Intelligence → AI Journal Matcher and enter your manuscript title, abstract and keywords for a ranked, explainable shortlist. ${
      watchlistCount > 0 ? `You currently have ${watchlistCount} journal(s) on your watchlist — check they're still Active before submitting.` : "You have no watchlisted journals yet."
    }`;
  }

  if (/objective|research question/.test(q)) {
    if (!mostRecentProject) return "Create a research project first to track objectives and questions.";
    const problem = await db.problemStatement.findFirst({ where: { projectId: mostRecentProject.id } });
    if (!problem) return `No problem statement recorded yet for "${mostRecentProject.title}". Use the Research Problem Builder to define it, which will also help align your research questions and objectives.`;
    return `Your problem statement for "${mostRecentProject.title}" is recorded. This platform does not yet auto-detect RQ/RO misalignment — review the alignment manually: every objective should map to a research question and at least one hypothesis or analysis.`;
  }

  if (/discuss|finding/.test(q)) {
    if (!mostRecentProject) return "Create a research project and record analysis results first.";
    const records = await db.analysisRecord.findMany({ where: { projectId: mostRecentProject.id }, orderBy: { createdAt: "desc" }, take: 3 });
    if (records.length === 0) return `No analysis results recorded yet for "${mostRecentProject.title}". Record results in Data & Analysis first.`;
    return `Recent results for "${mostRecentProject.title}":\n${records
      .map((r) => `• ${r.analysisType}: ${r.resultSummary.slice(0, 150)}`)
      .join("\n")}\nIn your Discussion, connect each result back to your research questions and prior literature — state whether it supports, contradicts, or extends existing findings.`;
  }

  return "I can help with: what to work on next, framework weaknesses, journal selection, objective/question alignment, and what to discuss from your findings. Try rephrasing your question around one of these, or check the Dashboard's Recommended Next Actions.";
}
