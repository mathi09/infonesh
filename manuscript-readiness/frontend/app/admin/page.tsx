"use client";

import { useState } from "react";
import { Audit } from "@/components/admin/Audit";
import { ConfigEditor } from "@/components/admin/ConfigEditor";
import { Library } from "@/components/admin/Library";
import { Lists } from "@/components/admin/Lists";
import { Overview } from "@/components/admin/Overview";
import { SettingsKeys } from "@/components/admin/SettingsKeys";
import { Usage } from "@/components/admin/Usage";
import { Users } from "@/components/admin/Users";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

const TABS = [
  { id: "overview", el: Overview },
  { id: "users", el: Users },
  { id: "usage", el: Usage },
  { id: "library", el: Library },
  { id: "lists", el: Lists },
  { id: "settings", el: SettingsKeys },
  { id: "config", el: ConfigEditor },
  { id: "audit", el: Audit },
] as const;

export default function Page() {
  const { t } = useI18n();
  const { user } = useAuth();
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("overview");
  if (user?.role !== "master_admin")
    return (
      <section className="card max-w-xl">
        <h1 className="text-xl font-semibold">{t("nav.admin")}</h1>
        <p className="mt-2 text-stone-700">{t("admin.only_admins")}</p>
      </section>
    );
  const Current = TABS.find((x) => x.id === tab)?.el ?? Overview;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{t("nav.admin")}</h1>
      <div role="tablist" aria-label={t("nav.admin")} className="flex flex-wrap gap-1 border-b border-stone-200">
        {TABS.map((x) => (
          <button
            key={x.id}
            type="button"
            role="tab"
            id={`tab-${x.id}`}
            aria-selected={tab === x.id}
            aria-controls="admin-panel"
            className={`-mb-px rounded-t border px-3 py-1.5 text-sm ${
              tab === x.id
                ? "border-stone-200 border-b-white bg-white font-medium text-accent"
                : "border-transparent text-stone-600 hover:text-ink"
            }`}
            onClick={() => setTab(x.id)}
          >
            {t(`admin.tab.${x.id}`)}
          </button>
        ))}
      </div>
      <div role="tabpanel" id="admin-panel" aria-labelledby={`tab-${tab}`}>
        <Current />
      </div>
    </div>
  );
}
