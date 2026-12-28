import { requireRole } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { addSupervisee } from "./actions";
import { SUPERVISION_STAGES, SUPERVISION_STAGE_LABELS } from "@/lib/constants";
import { GraduationCap } from "lucide-react";
import Link from "next/link";

export default async function SupervisionPage() {
  const user = await requireRole(["SUPERVISOR", "FACULTY_ADMIN", "UNIVERSITY_ADMIN", "SYSTEM_ADMIN"]);
  const supervisees = await db.supervision.findMany({
    where: { supervisorId: user.id },
    include: { student: { include: { profile: true } } },
    orderBy: { updatedAt: "desc" },
  });

  const stageIndex = (s: string) => SUPERVISION_STAGES.indexOf(s as (typeof SUPERVISION_STAGES)[number]);

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-navy-900/10 p-2.5 text-navy-900">
          <GraduationCap className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Postgraduate Supervision</h1>
          <p className="mt-0.5 text-sm text-slate-500">{supervisees.length} student(s) under your supervision.</p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Register Supervisee</CardTitle>
        </CardHeader>
        <CardContent>
          <form action={addSupervisee} className="grid gap-3 sm:grid-cols-4">
            <Input name="studentEmail" type="email" placeholder="student@university.edu" required className="sm:col-span-2" />
            <Select name="programme" defaultValue="">
              <option value="">Programme…</option>
              <option value="PhD">PhD</option>
              <option value="Master">Master</option>
            </Select>
            <Input name="thesisTitle" placeholder="Thesis title" />
            <Button type="submit" className="sm:col-span-4 sm:w-fit">
              Add Supervisee
            </Button>
          </form>
          <p className="mt-2 text-xs text-slate-400">The student must already have a registered account.</p>
        </CardContent>
      </Card>

      {supervisees.length === 0 ? (
        <EmptyState title="No supervisees registered yet" />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {supervisees.map((s) => (
            <Link key={s.id} href={`/supervision/${s.id}`}>
              <Card className="h-full p-4 hover:border-royal-400">
                <div className="flex items-start justify-between">
                  <div>
                    <p className="text-sm font-semibold text-navy-950">{s.student.profile?.fullName ?? s.student.email}</p>
                    <p className="text-xs text-slate-500">{s.programme} {s.thesisTitle ? `· ${s.thesisTitle}` : ""}</p>
                  </div>
                  <Badge tone="royal">{SUPERVISION_STAGE_LABELS[s.stage]}</Badge>
                </div>
                <div className="mt-3 flex gap-1">
                  {SUPERVISION_STAGES.map((stage, i) => (
                    <div key={stage} className={`h-1.5 flex-1 rounded-full ${i <= stageIndex(s.stage) ? "bg-royal-500" : "bg-slate-200"}`} />
                  ))}
                </div>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
