"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, errorText } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { EMPTY_PROFILE, ProfileForm, type ProfileData } from "@/components/ProfileForm";

export default function NewProfilePage() {
  const { t, locale } = useI18n();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save(profile: ProfileData, visibility: string, note: string) {
    setBusy(true);
    setError(null);
    try {
      await api.post("/api/profiles", { profile, visibility, change_note: note || null });
      router.push("/profiles");
    } catch (e) {
      setError(errorText(e, locale));
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">{t("profiles.new")}</h1>
      {error && <p className="rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      <ProfileForm initial={EMPTY_PROFILE} visibility="private" onSubmit={save} busy={busy} />
    </div>
  );
}
