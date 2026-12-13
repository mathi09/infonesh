"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { AuthCard, FormMessage } from "@/components/AuthCard";
import { api, errorText } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

function Verify() {
  const { t, locale } = useI18n();
  const token = useSearchParams().get("token") ?? "";
  const [state, setState] = useState<"working" | "ok" | "error">("working");
  const [error, setError] = useState("");
  const sent = useRef(false);

  useEffect(() => {
    if (sent.current) return; // the link works once; do not send it twice
    sent.current = true;
    if (!token) {
      setState("error");
      setError(t("auth.token_missing"));
      return;
    }
    api
      .post("/api/auth/verify-email", { token })
      .then(() => setState("ok"))
      .catch((e) => {
        setState("error");
        setError(errorText(e, locale));
      });
  }, [token, locale, t]);

  return (
    <AuthCard title={t("auth.verify_title")}>
      {state === "working" && <FormMessage kind="info">{t("auth.verifying")}</FormMessage>}
      {state === "ok" && <FormMessage kind="ok">{t("auth.verified")}</FormMessage>}
      {state === "error" && <FormMessage kind="error">{error}</FormMessage>}
      <Link href="/login" className="btn inline-block">
        {t("auth.sign_in")}
      </Link>
    </AuthCard>
  );
}

export default function Page() {
  return (
    <Suspense>
      <Verify />
    </Suspense>
  );
}
