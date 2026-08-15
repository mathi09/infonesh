import Link from "next/link";
import { AuthShell } from "../AuthShell";
import { RegisterForm } from "./RegisterForm";
import { db } from "@/lib/db";

export default async function RegisterPage() {
  const institutions = await db.institution.findMany({
    include: { faculties: { include: { departments: true } } },
    orderBy: { name: "asc" },
  });

  return (
    <AuthShell
      title="Create your academic account"
      subtitle="Build your research profile and start your workspace."
      footer={
        <>
          Already have an account?{" "}
          <Link href="/login" className="font-medium text-royal-600 hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <RegisterForm institutions={institutions} />
    </AuthShell>
  );
}
