import "server-only";
import { cache } from "react";
import { redirect } from "next/navigation";
import bcrypt from "bcryptjs";
import { db } from "@/lib/db";
import { getSessionPayload } from "@/lib/session";
import type { Role } from "@/lib/constants";

export async function hashPassword(password: string) {
  return bcrypt.hash(password, 12);
}

export async function verifyPassword(password: string, hash: string) {
  return bcrypt.compare(password, hash);
}

// Cached per-request: safe to call multiple times across a render tree.
export const getCurrentUser = cache(async () => {
  const session = await getSessionPayload();
  if (!session) return null;

  const user = await db.user.findUnique({
    where: { id: session.userId },
    include: {
      profile: true,
      institution: true,
      faculty: true,
      department: true,
      centre: true,
    },
  });

  if (!user || user.status !== "ACTIVE") return null;
  return user;
});

export async function requireUser() {
  const user = await getCurrentUser();
  if (!user) redirect("/login");
  return user;
}

export async function requireRole(roles: Role[]) {
  const user = await requireUser();
  if (!roles.includes(user.role as Role)) {
    redirect("/dashboard?error=forbidden");
  }
  return user;
}
