import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Form";
import { Button, LinkButton } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { createGrant, updateGrantStatus } from "./actions";
import { GRANT_STATUSES } from "@/lib/constants";
import { Wallet, Target } from "lucide-react";

export default async function GrantsPage() {
  const user = await requireUser();
  const [grants, projects] = await Promise.all([
    db.grant.findMany({ where: { OR: [{ piId: user.id }, { members: { some: { userId: user.id } } }] }, orderBy: { updatedAt: "desc" } }),
    db.researchProject.findMany({ where: { leaderId: user.id }, select: { id: true, title: true } }),
  ]);

  const totalReceived = grants.reduce((sum, g) => sum + (g.amountReceived ?? 0), 0);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="rounded-lg bg-gold-500/15 p-2.5 text-gold-500">
            <Wallet className="h-6 w-6" />
          </div>
          <div>
            <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Grant Management</h1>
            <p className="mt-0.5 text-sm text-slate-500">{grants.length} grant(s) &middot; RM {totalReceived.toLocaleString()} received</p>
          </div>
        </div>
        <LinkButton href="/grants/opportunities" variant="secondary">
          <Target className="h-4 w-4" /> Find Grant Opportunities
        </LinkButton>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>New Grant</CardTitle>
        </CardHeader>
        <CardContent>
          <form action={createGrant} className="grid gap-3 sm:grid-cols-4">
            <Input name="title" placeholder="Grant title" required className="sm:col-span-2" />
            <Input name="fundingAgency" placeholder="Funding agency" required />
            <Input name="category" placeholder="Category" />
            <Input name="amountRequested" type="number" placeholder="Amount requested" />
            {projects.length > 0 ? (
              <Select name="projectId" defaultValue="">
                <option value="">No linked project</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                  </option>
                ))}
              </Select>
            ) : null}
            <Button type="submit" className="sm:col-span-4 sm:w-fit">
              Add Grant
            </Button>
          </form>
        </CardContent>
      </Card>

      {grants.length === 0 ? (
        <EmptyState title="No grants recorded yet" />
      ) : (
        <div className="space-y-2">
          {grants.map((g) => (
            <Card key={g.id} className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <p className="text-sm font-medium text-navy-950">{g.title}</p>
                <p className="text-xs text-slate-500">
                  {g.fundingAgency} {g.amountRequested ? `· RM ${g.amountRequested.toLocaleString()} requested` : ""}
                </p>
              </div>
              <form action={updateGrantStatus} className="flex gap-2">
                <input type="hidden" name="id" value={g.id} />
                <Select name="status" defaultValue={g.status} className="w-44">
                  {GRANT_STATUSES.map((s) => (
                    <option key={s} value={s}>
                      {s.replace("_", " ")}
                    </option>
                  ))}
                </Select>
                <Button type="submit" size="sm" variant="secondary">
                  Update
                </Button>
              </form>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
