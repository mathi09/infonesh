import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { addEvent, deleteEvent } from "./actions";
import { CalendarClock, X } from "lucide-react";

interface AgendaItem {
  id: string;
  title: string;
  type: string;
  date: Date;
  deletable: boolean;
}

const EVENT_TYPES = ["Submission", "Revision", "Grant", "Conference", "Milestone", "Meeting", "Data Collection"];

export default async function CalendarPage() {
  const user = await requireUser();

  const [events, manuscripts, milestones] = await Promise.all([
    db.calendarEvent.findMany({ where: { userId: user.id }, orderBy: { eventDate: "asc" } }),
    db.manuscript.findMany({ where: { correspondingAuthorId: user.id, revisionDeadline: { not: null } } }),
    db.milestone.findMany({
      where: { project: { OR: [{ leaderId: user.id }, { members: { some: { userId: user.id } } }] }, completed: false, dueDate: { not: null } },
      include: { project: true },
    }),
  ]);

  const agenda: AgendaItem[] = [
    ...events.map((e) => ({ id: e.id, title: e.title, type: e.type, date: e.eventDate, deletable: true })),
    ...manuscripts.map((m) => ({ id: m.id, title: `Revision due: ${m.title}`, type: "Revision", date: m.revisionDeadline!, deletable: false })),
    ...milestones.map((m) => ({ id: m.id, title: `${m.title} (${m.project.title})`, type: "Milestone", date: m.dueDate!, deletable: false })),
  ].sort((a, b) => a.date.getTime() - b.date.getTime());

  const now = new Date();
  const upcoming = agenda.filter((a) => a.date >= now);
  const past = agenda.filter((a) => a.date < now).reverse();

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
          <CalendarClock className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Research Calendar</h1>
          <p className="mt-0.5 text-sm text-slate-500">Manual events plus automatically surfaced manuscript and milestone deadlines.</p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Add Event</CardTitle>
        </CardHeader>
        <CardContent>
          <form action={addEvent} className="grid gap-3 sm:grid-cols-4">
            <Input name="title" placeholder="Event title" required className="sm:col-span-2" />
            <Select name="type">
              {EVENT_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </Select>
            <Input name="eventDate" type="date" required />
            <Button type="submit" className="sm:col-span-4 sm:w-fit">
              Add to Calendar
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Upcoming ({upcoming.length})</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {upcoming.length === 0 ? (
            <EmptyState title="Nothing scheduled" />
          ) : (
            upcoming.map((a) => (
              <div key={`${a.type}-${a.id}`} className="flex items-center justify-between rounded-lg border border-slate-200 px-4 py-2.5">
                <div>
                  <p className="text-sm font-medium text-navy-950">{a.title}</p>
                  <p className="text-xs text-slate-500">{a.date.toLocaleDateString()}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone="royal">{a.type}</Badge>
                  {a.deletable ? (
                    <form action={deleteEvent}>
                      <input type="hidden" name="id" value={a.id} />
                      <button type="submit" className="text-slate-300 hover:text-danger-600">
                        <X className="h-4 w-4" />
                      </button>
                    </form>
                  ) : null}
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {past.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>Past</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {past.slice(0, 10).map((a) => (
              <div key={`${a.type}-${a.id}`} className="flex items-center justify-between rounded-lg border border-slate-100 px-4 py-2 opacity-60">
                <p className="text-xs text-navy-900">{a.title}</p>
                <p className="text-xs text-slate-400">{a.date.toLocaleDateString()}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
