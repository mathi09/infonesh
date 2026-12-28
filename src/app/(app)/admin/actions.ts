"use server";

import { requireRole } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { ALL_ROLES } from "@/lib/constants";

export async function changeUserRole(formData: FormData) {
  const admin = await requireRole(["SYSTEM_ADMIN"]);
  const userId = String(formData.get("userId"));
  const role = String(formData.get("role"));
  if (!ALL_ROLES.includes(role as (typeof ALL_ROLES)[number])) return;
  if (userId === admin.id) return;

  await db.user.update({ where: { id: userId }, data: { role } });
  await db.systemLog.create({ data: { userId: admin.id, action: "ROLE_CHANGE", details: `target=${userId} role=${role}` } });
  revalidatePath("/admin/users");
}

export async function toggleUserStatus(formData: FormData) {
  const admin = await requireRole(["SYSTEM_ADMIN"]);
  const userId = String(formData.get("userId"));
  if (userId === admin.id) return;

  const user = await db.user.findUnique({ where: { id: userId } });
  if (!user) return;

  const newStatus = user.status === "ACTIVE" ? "SUSPENDED" : "ACTIVE";
  await db.user.update({ where: { id: userId }, data: { status: newStatus } });
  await db.systemLog.create({ data: { userId: admin.id, action: "STATUS_CHANGE", details: `target=${userId} status=${newStatus}` } });
  revalidatePath("/admin/users");
}
