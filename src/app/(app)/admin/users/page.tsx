import { requireRole } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Select } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { changeUserRole, toggleUserStatus } from "../actions";
import { ALL_ROLES, ROLE_LABELS, type Role } from "@/lib/constants";

export default async function AdminUsersPage() {
  const admin = await requireRole(["SYSTEM_ADMIN"]);
  const users = await db.user.findMany({
    include: { profile: true, faculty: true },
    orderBy: { createdAt: "desc" },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">User Management</h1>
        <p className="mt-0.5 text-sm text-slate-500">{users.length} registered user(s)</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>All Users</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {users.map((u) => (
            <div key={u.id} className="flex flex-col gap-2 rounded-lg border border-slate-200 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <p className="text-sm font-medium text-navy-950">{u.profile?.fullName ?? u.email}</p>
                <p className="text-xs text-slate-500">
                  {u.email} {u.faculty ? `· ${u.faculty.name}` : ""}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={u.status === "ACTIVE" ? "success" : "danger"}>{u.status}</Badge>
                {u.id === admin.id ? (
                  <Badge tone="gold">You</Badge>
                ) : (
                  <>
                    <form action={changeUserRole} className="flex items-center gap-1">
                      <input type="hidden" name="userId" value={u.id} />
                      <Select name="role" defaultValue={u.role} className="w-52">
                        {ALL_ROLES.map((r) => (
                          <option key={r} value={r}>
                            {ROLE_LABELS[r as Role]}
                          </option>
                        ))}
                      </Select>
                      <Button type="submit" size="sm" variant="secondary">
                        Set
                      </Button>
                    </form>
                    <form action={toggleUserStatus}>
                      <input type="hidden" name="userId" value={u.id} />
                      <Button type="submit" size="sm" variant={u.status === "ACTIVE" ? "danger" : "secondary"}>
                        {u.status === "ACTIVE" ? "Suspend" : "Reactivate"}
                      </Button>
                    </form>
                  </>
                )}
              </div>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
