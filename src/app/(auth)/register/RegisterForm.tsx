"use client";

import { useActionState, useMemo, useState } from "react";
import { registerAction } from "../actions";
import { Input, Label, Select } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { ROLE_LABELS } from "@/lib/constants";

type Dept = { id: string; name: string; facultyId: string };
type Faculty = { id: string; name: string; institutionId: string; departments: Dept[] };
type Institution = { id: string; name: string; faculties: Faculty[] };

const POSITIONS = [
  "Professor",
  "Associate Professor",
  "Senior Lecturer",
  "Lecturer",
  "Research Fellow",
  "Postdoctoral Researcher",
  "PhD Student",
  "Master Student",
  "Research Assistant",
];

const SELF_SERVICE_ROLES = ["RESEARCHER", "SUPERVISOR", "STUDENT", "FACULTY_ADMIN"] as const;

export function RegisterForm({ institutions }: { institutions: Institution[] }) {
  const [state, formAction, pending] = useActionState(registerAction, undefined);
  const [institutionId, setInstitutionId] = useState(institutions[0]?.id ?? "");
  const [facultyId, setFacultyId] = useState("");

  const faculties = useMemo(
    () => institutions.find((i) => i.id === institutionId)?.faculties ?? [],
    [institutions, institutionId]
  );
  const departments = useMemo(
    () => faculties.find((f) => f.id === facultyId)?.departments ?? [],
    [faculties, facultyId]
  );

  return (
    <form action={formAction} className="space-y-4">
      {state?.error ? (
        <div className="rounded-lg bg-danger-100 px-3 py-2 text-xs text-danger-600">{state.error}</div>
      ) : null}
      <div>
        <Label htmlFor="fullName">Full name</Label>
        <Input id="fullName" name="fullName" required placeholder="Dr Jane Wilson" />
        {state?.fieldErrors?.fullName ? <p className="mt-1 text-xs text-danger-600">{state.fieldErrors.fullName}</p> : null}
      </div>
      <div>
        <Label htmlFor="email">Email address</Label>
        <Input id="email" name="email" type="email" required placeholder="you@university.edu" />
        {state?.fieldErrors?.email ? <p className="mt-1 text-xs text-danger-600">{state.fieldErrors.email}</p> : null}
      </div>
      <div>
        <Label htmlFor="password">Password</Label>
        <Input id="password" name="password" type="password" required minLength={8} placeholder="At least 8 characters" />
        {state?.fieldErrors?.password ? <p className="mt-1 text-xs text-danger-600">{state.fieldErrors.password}</p> : null}
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <Label htmlFor="role">I am a</Label>
          <Select id="role" name="role" defaultValue="RESEARCHER" required>
            {SELF_SERVICE_ROLES.map((r) => (
              <option key={r} value={r}>
                {ROLE_LABELS[r]}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="position">Academic position</Label>
          <Select id="position" name="position" defaultValue="">
            <option value="">Select…</option>
            {POSITIONS.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </Select>
        </div>
      </div>

      {institutions.length > 0 ? (
        <div className="grid grid-cols-1 gap-3 rounded-lg border border-slate-200 p-3">
          <p className="text-xs font-medium text-slate-500">Institutional affiliation (optional)</p>
          <div className="grid grid-cols-3 gap-2">
            <Select
              name="institutionId"
              value={institutionId}
              onChange={(e) => {
                setInstitutionId(e.target.value);
                setFacultyId("");
              }}
            >
              <option value="">None</option>
              {institutions.map((i) => (
                <option key={i.id} value={i.id}>
                  {i.name}
                </option>
              ))}
            </Select>
            <Select name="facultyId" value={facultyId} onChange={(e) => setFacultyId(e.target.value)}>
              <option value="">Faculty…</option>
              {faculties.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name}
                </option>
              ))}
            </Select>
            <Select name="departmentId" defaultValue="">
              <option value="">Department…</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </Select>
          </div>
        </div>
      ) : null}

      <Button type="submit" className="w-full" disabled={pending}>
        {pending ? "Creating account…" : "Create academic account"}
      </Button>
    </form>
  );
}
