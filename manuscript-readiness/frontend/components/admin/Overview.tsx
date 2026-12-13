"use client";

import { formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { AdminOverview } from "@/lib/types";
import { Loading, Stat, useAdminData, usd } from "./shared";

export function Overview() {
  const { t, locale } = useI18n();
  const { data, error } = useAdminData<AdminOverview>("/api/admin/overview");
  if (!data) return <Loading error={error} />;
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat
          label={t("admin.stat.users")}
          value={data.users}
          note={t("admin.stat.users_note", { active: data.active_users, admins: data.admins })}
        />
        <Stat
          label={t("admin.stat.runs")}
          value={data.runs_this_month}
          note={t("admin.since", { date: formatDate(data.month_start, locale) })}
        />
        <Stat
          label={t("admin.stat.ai_cost")}
          value={data.ai_cost_this_month_usd == null ? t("common.not_provided") : usd(data.ai_cost_this_month_usd)}
          note={data.ai_prices_configured ? t("admin.since", { date: formatDate(data.month_start, locale) }) : t("admin.no_prices")}
        />
        <Stat
          label={t("admin.stat.manuscripts")}
          value={data.manuscripts_stored}
          note={t("admin.stat.retention", { days: data.retention_days })}
        />
      </div>
      <section className="card space-y-2 text-sm">
        <h2 className="text-lg font-semibold">{t("admin.status")}</h2>
        <ul className="space-y-1">
          <li>{data.contact_email_set ? t("admin.contact_set") : t("admin.contact_missing")}</li>
          <li>{data.email_delivery === "smtp" ? t("admin.mail_smtp") : t("admin.mail_outbox")}</li>
          <li>{t("admin.shared_count", { n: data.shared_profiles })}</li>
        </ul>
        <p className="text-xs text-stone-500">{t("admin.metadata_only")}</p>
      </section>
    </div>
  );
}
