import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Textarea } from "@/components/ui/Form";
import { Button, LinkButton } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { sendCollaborationRequest, respondToCollaboration } from "./actions";
import { Users, Search } from "lucide-react";

export default async function CollaborationPage() {
  const user = await requireUser();
  const [sent, received] = await Promise.all([
    db.collaboration.findMany({ where: { requesterId: user.id }, include: { recipient: { include: { profile: true } } }, orderBy: { createdAt: "desc" } }),
    db.collaboration.findMany({ where: { recipientId: user.id }, include: { requester: { include: { profile: true } } }, orderBy: { createdAt: "desc" } }),
  ]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
            <Users className="h-6 w-6" />
          </div>
          <div>
            <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Research Collaboration Hub</h1>
            <p className="mt-0.5 text-sm text-slate-500">Send, track and respond to collaboration invitations.</p>
          </div>
        </div>
        <LinkButton href="/collaboration/experts" variant="secondary">
          <Search className="h-4 w-4" /> Find Experts
        </LinkButton>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Invite a Collaborator</CardTitle>
        </CardHeader>
        <CardContent>
          <form action={sendCollaborationRequest} className="grid gap-3 sm:grid-cols-3">
            <Input name="recipientEmail" type="email" placeholder="colleague@university.edu" required />
            <Input name="topic" placeholder="Topic" />
            <Textarea name="message" placeholder="Message" rows={1} />
            <Button type="submit" className="sm:col-span-3 sm:w-fit">
              Send Invitation
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Received Invitations</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {received.length === 0 ? (
            <EmptyState title="No invitations received" />
          ) : (
            received.map((c) => (
              <div key={c.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-4 py-2.5">
                <div>
                  <p className="text-sm font-medium text-navy-950">{c.requester.profile?.fullName ?? c.requester.email}</p>
                  <p className="text-xs text-slate-500">{c.topic} {c.message ? `— ${c.message}` : ""}</p>
                </div>
                {c.status === "PENDING" ? (
                  <div className="flex gap-2">
                    <form action={respondToCollaboration}>
                      <input type="hidden" name="id" value={c.id} />
                      <input type="hidden" name="status" value="ACCEPTED" />
                      <Button type="submit" size="sm" variant="gold">
                        Accept
                      </Button>
                    </form>
                    <form action={respondToCollaboration}>
                      <input type="hidden" name="id" value={c.id} />
                      <input type="hidden" name="status" value="DECLINED" />
                      <Button type="submit" size="sm" variant="ghost">
                        Decline
                      </Button>
                    </form>
                  </div>
                ) : (
                  <Badge tone={c.status === "ACCEPTED" ? "success" : "slate"}>{c.status}</Badge>
                )}
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Sent Invitations</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {sent.length === 0 ? (
            <EmptyState title="No invitations sent" />
          ) : (
            sent.map((c) => (
              <div key={c.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-4 py-2.5">
                <div>
                  <p className="text-sm font-medium text-navy-950">{c.recipient.profile?.fullName ?? c.recipient.email}</p>
                  <p className="text-xs text-slate-500">{c.topic}</p>
                </div>
                <Badge tone={c.status === "ACCEPTED" ? "success" : c.status === "DECLINED" ? "danger" : "warning"}>{c.status}</Badge>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
