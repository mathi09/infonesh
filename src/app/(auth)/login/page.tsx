import Link from "next/link";
import { AuthShell } from "../AuthShell";
import { LoginForm } from "./LoginForm";
import { Notice } from "@/components/ui/Notice";

export default function LoginPage() {
  return (
    <AuthShell
      title="Welcome back"
      subtitle="Sign in to continue your research."
      footer={
        <>
          New to MJ Research Navigator AI?{" "}
          <Link href="/register" className="font-medium text-royal-600 hover:underline">
            Create an academic account
          </Link>
        </>
      }
    >
      <LoginForm />
      <div className="mt-6">
        <Notice tone="info">
          Demo credentials — Professor: <strong>prof.aisha@mjnavigator.edu</strong> · Researcher:{" "}
          <strong>dr.tan@mjnavigator.edu</strong> · Student: <strong>siti.phd@mjnavigator.edu</strong> · Admin:{" "}
          <strong>admin@mjnavigator.edu</strong> — password for all demo accounts: <strong>Password123!</strong>
        </Notice>
      </div>
    </AuthShell>
  );
}
