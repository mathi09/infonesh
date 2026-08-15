"use server";

import { z } from "zod";
import { db } from "@/lib/db";
import { hashPassword, verifyPassword } from "@/lib/auth";
import { createSession, destroySession } from "@/lib/session";
import { redirect } from "next/navigation";
import { ROLES } from "@/lib/constants";

const SELF_SERVICE_ROLES = [ROLES.RESEARCHER, ROLES.SUPERVISOR, ROLES.STUDENT, ROLES.FACULTY_ADMIN] as const;

const registerSchema = z.object({
  fullName: z.string().trim().min(2, "Full name is required").max(120),
  email: z.string().trim().toLowerCase().email("Enter a valid email address"),
  password: z.string().min(8, "Password must be at least 8 characters"),
  role: z.enum(SELF_SERVICE_ROLES),
  position: z.string().trim().max(80).optional(),
  institutionId: z.string().optional(),
  facultyId: z.string().optional(),
  departmentId: z.string().optional(),
});

export type FormState = { error?: string; fieldErrors?: Record<string, string> } | undefined;

export async function registerAction(_prev: FormState, formData: FormData): Promise<FormState> {
  const parsed = registerSchema.safeParse({
    fullName: formData.get("fullName"),
    email: formData.get("email"),
    password: formData.get("password"),
    role: formData.get("role"),
    position: formData.get("position") || undefined,
    institutionId: formData.get("institutionId") || undefined,
    facultyId: formData.get("facultyId") || undefined,
    departmentId: formData.get("departmentId") || undefined,
  });

  if (!parsed.success) {
    const fieldErrors: Record<string, string> = {};
    for (const issue of parsed.error.issues) {
      fieldErrors[String(issue.path[0])] = issue.message;
    }
    return { error: "Please fix the errors below.", fieldErrors };
  }

  const { fullName, email, password, role, position, institutionId, facultyId, departmentId } = parsed.data;

  const existing = await db.user.findUnique({ where: { email } });
  if (existing) {
    return { error: "An account with this email already exists.", fieldErrors: { email: "Already registered" } };
  }

  const passwordHash = await hashPassword(password);

  const user = await db.user.create({
    data: {
      email,
      passwordHash,
      role,
      institutionId: institutionId || undefined,
      facultyId: facultyId || undefined,
      departmentId: departmentId || undefined,
      profile: {
        create: {
          fullName,
          position: position || undefined,
        },
      },
    },
  });

  await db.systemLog.create({
    data: { userId: user.id, action: "USER_REGISTERED", details: `role=${role}` },
  });

  await createSession({ userId: user.id, role: user.role });
  redirect("/dashboard");
}

const loginSchema = z.object({
  email: z.string().trim().toLowerCase().email(),
  password: z.string().min(1),
});

export async function loginAction(_prev: FormState, formData: FormData): Promise<FormState> {
  const parsed = loginSchema.safeParse({
    email: formData.get("email"),
    password: formData.get("password"),
  });

  if (!parsed.success) {
    return { error: "Enter a valid email and password." };
  }

  const { email, password } = parsed.data;
  const user = await db.user.findUnique({ where: { email } });

  if (!user || user.status !== "ACTIVE") {
    return { error: "Invalid email or password." };
  }

  const valid = await verifyPassword(password, user.passwordHash);
  if (!valid) {
    return { error: "Invalid email or password." };
  }

  await db.user.update({ where: { id: user.id }, data: { lastLoginAt: new Date() } });
  await db.systemLog.create({ data: { userId: user.id, action: "USER_LOGIN" } });

  await createSession({ userId: user.id, role: user.role });
  redirect("/dashboard");
}

export async function logoutAction() {
  await destroySession();
  redirect("/login");
}
