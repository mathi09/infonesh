import { requireUser } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Textarea } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { matchGrantOpportunities } from "@/lib/heuristics/grantMatcher";
import { Target } from "lucide-react";

export default async function GrantOpportunitiesPage({
  searchParams,
}: {
  searchParams: Promise<{ profile?: string }>;
}) {
  const user = await requireUser();
  const sp = await searchParams;

  const defaultProfile = [user.profile?.researchInterests, user.profile?.expertiseAreas, user.profile?.keywords].filter(Boolean).join(", ");
  const query = sp.profile ?? defaultProfile;
  const matches = query ? await matchGrantOpportunities(query) : [];

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-gold-500/15 p-2.5 text-gold-500">
          <Target className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">AI Grant Opportunity Matcher</h1>
          <p className="mt-0.5 text-sm text-slate-500">Matched against grant opportunities added by research administrators.</p>
        </div>
      </div>

      <Card>
        <CardContent className="pt-5">
          <form action="/grants/opportunities" className="flex gap-2">
            <Textarea name="profile" rows={2} defaultValue={query} placeholder="Your expertise and project idea…" className="flex-1" />
            <Button type="submit">Find Matches</Button>
          </form>
        </CardContent>
      </Card>

      {matches.length === 0 ? (
        <EmptyState title="No grant opportunities matched" description="Ask a research administrator to add grant opportunities, or broaden your description." />
      ) : (
        <div className="space-y-3">
          {matches.map(({ opportunity, score }) => (
            <Card key={opportunity.id}>
              <CardHeader className="flex flex-row items-start justify-between">
                <div>
                  <CardTitle>{opportunity.title}</CardTitle>
                  <p className="mt-0.5 text-xs text-slate-500">{opportunity.agency}</p>
                </div>
                <div className="text-right">
                  <p className="text-xl font-semibold text-royal-600">{Math.round(score * 100)}%</p>
                  <p className="text-[10px] text-slate-400">Grant Fit Score</p>
                </div>
              </CardHeader>
              <CardContent>
                <p className="text-xs text-slate-600">{opportunity.description}</p>
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  {opportunity.category ? <Badge tone="slate">{opportunity.category}</Badge> : null}
                  {opportunity.amount ? <Badge tone="gold">RM {opportunity.amount.toLocaleString()}</Badge> : null}
                  {opportunity.deadline ? <Badge tone="warning">Deadline {opportunity.deadline.toLocaleDateString()}</Badge> : null}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
