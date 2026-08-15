"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { z } from "zod";

const profileSchema = z.object({
  fullName: z.string().trim().min(2).max(120),
  academicTitle: z.string().trim().max(80).optional(),
  position: z.string().trim().max(80).optional(),
  researchInterests: z.string().trim().max(500).optional(),
  expertiseAreas: z.string().trim().max(500).optional(),
  keywords: z.string().trim().max(500).optional(),
  orcid: z.string().trim().max(40).optional(),
  scopusAuthorId: z.string().trim().max(40).optional(),
  googleScholarUrl: z.string().trim().max(300).optional(),
  wosResearcherId: z.string().trim().max(40).optional(),
  researchGateUrl: z.string().trim().max(300).optional(),
  linkedinUrl: z.string().trim().max(300).optional(),
  bio: z.string().trim().max(2000).optional(),
});

export async function updateProfile(formData: FormData) {
  const user = await requireUser();
  const parsed = profileSchema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;

  await db.profile.upsert({
    where: { userId: user.id },
    update: parsed.data,
    create: { userId: user.id, ...parsed.data },
  });

  revalidatePath("/profile");
  revalidatePath("/dashboard");
}
