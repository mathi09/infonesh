"use server";

import { requireRole } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import ExcelJS from "exceljs";

export interface ImportReport {
  error?: string;
  worksheet?: string;
  totalRows?: number;
  added?: number;
  statusChanged?: number;
  publisherChanged?: number;
  unchanged?: number;
  notFoundInNewFile?: number;
  label?: string;
}

function normIssn(v: unknown): string | null {
  if (v === null || v === undefined) return null;
  const s = String(v).replace(/[^0-9Xx]/g, "");
  return s || null;
}

function findColumn(headers: string[], candidates: string[]): number {
  const lower = headers.map((h) => (h ?? "").toLowerCase());
  for (const c of candidates) {
    const idx = lower.findIndex((h) => h.includes(c));
    if (idx !== -1) return idx;
  }
  return -1;
}

export async function importScopusFile(_prev: ImportReport | undefined, formData: FormData): Promise<ImportReport> {
  const admin = await requireRole(["SYSTEM_ADMIN"]);
  const file = formData.get("file") as File | null;
  const label = String(formData.get("label") ?? "").trim() || `Scopus Sources List imported ${new Date().toLocaleDateString()}`;

  if (!file || file.size === 0) {
    return { error: "Please choose an .xlsx file to upload." };
  }
  if (!file.name.toLowerCase().endsWith(".xlsx")) {
    return { error: "Only .xlsx files are supported." };
  }

  const buffer = Buffer.from(await file.arrayBuffer());
  const workbook = new ExcelJS.Workbook();
  try {
    await workbook.xlsx.load(buffer as unknown as ExcelJS.Buffer);
  } catch {
    return { error: "Could not read this file. Please confirm it is a valid Scopus Sources .xlsx export." };
  }

  const worksheet =
    workbook.worksheets.find((ws) => ws.name.toLowerCase().includes("scopus sources")) ?? workbook.worksheets[0];
  if (!worksheet) return { error: "No worksheet found in the uploaded file." };

  const headerRow = worksheet.getRow(1).values as unknown[];
  const headers = headerRow.map((h) => (h ? String(h) : ""));

  const col = {
    sourceId: findColumn(headers, ["sourcerecord id"]),
    title: findColumn(headers, ["source title"]),
    issn: findColumn(headers, ["issn"]),
    eissn: findColumn(headers, ["eissn"]),
    status: findColumn(headers, ["active or inactive"]),
    coverage: findColumn(headers, ["coverage"]),
    sourceType: findColumn(headers, ["source type"]),
    publisher: findColumn(headers, ["publisher"]),
    asjc: findColumn(headers, ["all science journal classification"]),
    oaStatus: findColumn(headers, ["open access status"]),
  };

  if (col.title === -1 || col.status === -1) {
    return { error: "Could not detect required columns (Source Title, Active or Inactive). Please confirm this is a Scopus Sources export." };
  }

  const existing = await db.journal.findMany({ where: { sourceId: { not: null } } });
  const existingBySourceId = new Map(existing.map((j) => [j.sourceId!, j]));
  const seenSourceIds = new Set<string>();

  let added = 0;
  let statusChanged = 0;
  let publisherChanged = 0;
  let unchanged = 0;

  const rows: { sourceId: string | null; title: string; issn: string | null; eissn: string | null; status: string; coverage: string | null; sourceType: string | null; publisher: string | null; asjc: string | null; oaStatus: string | null }[] = [];

  worksheet.eachRow({ includeEmpty: false }, (row, rowNumber) => {
    if (rowNumber === 1) return;
    const vals = row.values as unknown[];
    const get = (idx: number) => (idx === -1 ? undefined : vals[idx]);
    const title = get(col.title);
    if (!title) return;

    const statusRaw = String(get(col.status) ?? "").trim();
    rows.push({
      sourceId: get(col.sourceId) ? String(get(col.sourceId)) : null,
      title: String(title),
      issn: normIssn(get(col.issn)),
      eissn: normIssn(get(col.eissn)),
      status: statusRaw === "Active" ? "Active" : statusRaw === "Inactive" ? "Inactive" : "Unknown",
      coverage: get(col.coverage) ? String(get(col.coverage)) : null,
      sourceType: get(col.sourceType) ? String(get(col.sourceType)) : null,
      publisher: get(col.publisher) ? String(get(col.publisher)) : null,
      asjc: get(col.asjc) ? String(get(col.asjc)).replace(/\s+/g, "") : null,
      oaStatus: get(col.oaStatus) ? String(get(col.oaStatus)) : null,
    });
  });

  for (const r of rows) {
    if (r.sourceId) seenSourceIds.add(r.sourceId);
    const match = r.sourceId ? existingBySourceId.get(r.sourceId) : undefined;

    if (!match) {
      await db.journal.create({
        data: {
          sourceId: r.sourceId,
          title: r.title,
          titleLower: r.title.toLowerCase(),
          issn: r.issn,
          eissn: r.eissn,
          status: r.status,
          coverage: r.coverage,
          sourceType: r.sourceType,
          publisher: r.publisher,
          asjcCodes: r.asjc,
          oaStatus: r.oaStatus,
        },
      });
      added++;
      continue;
    }

    const statusDiffers = match.status !== r.status;
    const publisherDiffers = (match.publisher ?? "") !== (r.publisher ?? "");
    const otherDiffers = (match.coverage ?? "") !== (r.coverage ?? "") || (match.asjcCodes ?? "") !== (r.asjc ?? "");

    if (!statusDiffers && !publisherDiffers && !otherDiffers) {
      unchanged++;
      continue;
    }

    if (statusDiffers) {
      await db.journalStatusHistory.create({
        data: { journalId: match.id, previousStatus: match.status, newStatus: r.status, datasetLabel: label },
      });
      statusChanged++;
    }
    if (publisherDiffers) publisherChanged++;

    await db.journal.update({
      where: { id: match.id },
      data: {
        status: r.status,
        coverage: r.coverage,
        publisher: r.publisher,
        asjcCodes: r.asjc,
        oaStatus: r.oaStatus,
      },
    });
  }

  const notFoundInNewFile = Array.from(existingBySourceId.keys()).filter((id) => !seenSourceIds.has(id)).length;

  await db.datasetImport.create({
    data: {
      fileName: file.name,
      label,
      importedById: admin.id,
      totalSources: rows.length,
      added,
      removed: notFoundInNewFile,
      statusChanged,
      publisherChanged,
    },
  });

  await db.systemLog.create({ data: { userId: admin.id, action: "SCOPUS_DATA_IMPORT", details: `${label}: +${added} added, ${statusChanged} status changes` } });

  revalidatePath("/admin");
  revalidatePath("/admin/scopus-import");
  revalidatePath("/journals");

  return { worksheet: worksheet.name, totalRows: rows.length, added, statusChanged, publisherChanged, unchanged, notFoundInNewFile, label };
}
