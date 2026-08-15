import { PrismaClient } from "@prisma/client";
import { parse } from "csv-parse/sync";
import fs from "node:fs";
import path from "node:path";

const db = new PrismaClient();
const DIR = path.join(__dirname, "seed-data", "scopus");
const DATASET_LABEL = "Scopus Sources List imported July 2026";

function readCsv<T = Record<string, string>>(file: string): T[] {
  const raw = fs.readFileSync(path.join(DIR, file), "utf-8");
  return parse(raw, { columns: true, skip_empty_lines: true }) as T[];
}

export async function seedScopus() {
  console.log("Seeding ASJC classification codes…");
  const asjcRows = readCsv("asjc_codes.csv");
  await db.asjcCategory.createMany({
    data: asjcRows
      .filter((r) => r.code)
      .map((r) => ({
        code: parseInt(r.code, 10),
        description: r.description,
        prefix: r.prefix || null,
        supergroup: r.supergroup || null,
      })),
  });
  console.log(`  ${asjcRows.length} ASJC codes inserted.`);

  console.log("Seeding main Scopus Sources list (this may take a moment)…");
  const sourceRows = readCsv("scopus_sources.csv");
  const BATCH = 2000;
  for (let i = 0; i < sourceRows.length; i += BATCH) {
    const batch = sourceRows.slice(i, i + BATCH);
    await db.journal.createMany({
      data: batch.map((r) => ({
        sourceId: r.source_id || null,
        title: r.title,
        titleLower: r.title.toLowerCase(),
        issn: r.issn || null,
        eissn: r.eissn || null,
        status: r.status === "Active" ? "Active" : r.status === "Inactive" ? "Inactive" : "Unknown",
        coverage: r.coverage || null,
        discontinuedNote: r.discontinued_note || null,
        oaStatus: r.oa_status || null,
        sourceType: r.source_type || null,
        titleHistory: r.title_history || null,
        relatedTitle: r.related_title || null,
        publisher: r.publisher || null,
        asjcCodes: r.asjc_codes || null,
      })),
    });
    process.stdout.write(`\r  ${Math.min(i + BATCH, sourceRows.length)}/${sourceRows.length}`);
  }
  console.log(`\n  ${sourceRows.length} sources inserted.`);

  console.log("Seeding newly accepted titles…");
  const acceptedRows = readCsv("accepted_titles.csv");
  let acceptedInserted = 0;
  for (const r of acceptedRows) {
    if (!r.title) continue;
    const existing = await db.journal.findFirst({
      where: { OR: [{ issn: r.issn || "__none__" }, { eissn: r.eissn || "__none__" }, { titleLower: r.title.toLowerCase() }] },
    });
    if (existing) {
      if (existing.status !== "Newly Accepted") {
        await db.journal.update({
          where: { id: existing.id },
          data: { status: "Newly Accepted", acceptedDate: r.accepted_date ? new Date(r.accepted_date) : null },
        });
        await db.journalStatusHistory.create({
          data: {
            journalId: existing.id,
            previousStatus: existing.status,
            newStatus: "Newly Accepted",
            datasetLabel: DATASET_LABEL,
          },
        });
      }
    } else {
      await db.journal.create({
        data: {
          title: r.title,
          titleLower: r.title.toLowerCase(),
          issn: r.issn || null,
          eissn: r.eissn || null,
          status: "Newly Accepted",
          publisher: r.publisher || null,
          acceptedDate: r.accepted_date ? new Date(r.accepted_date) : null,
          sourceType: "Journal",
        },
      });
      acceptedInserted++;
    }
  }
  console.log(`  ${acceptedInserted} newly accepted titles inserted.`);

  console.log("Enriching discontinued titles with final coverage detail…");
  const discRows = readCsv("discontinued_titles.csv");
  let discEnriched = 0;
  let discInserted = 0;
  for (const r of discRows) {
    if (!r.title) continue;
    const sourceId = r.source_id ? String(parseInt(r.source_id, 10)) : null;
    const existing = sourceId
      ? await db.journal.findUnique({ where: { sourceId } })
      : await db.journal.findFirst({ where: { titleLower: r.title.toLowerCase() } });

    if (existing) {
      await db.journal.update({
        where: { id: existing.id },
        data: {
          status: "Inactive",
          indexationChange: r.indexation_change || null,
          finalYear: r.final_year || null,
          finalVolume: r.final_volume || null,
          finalIssue: r.final_issue || null,
          finalPages: r.final_pages || null,
        },
      });
      discEnriched++;
    } else {
      await db.journal.create({
        data: {
          sourceId,
          title: r.title,
          titleLower: r.title.toLowerCase(),
          issn: r.issn || null,
          eissn: r.eissn || null,
          status: "Inactive",
          publisher: r.publisher || null,
          indexationChange: r.indexation_change || null,
          finalYear: r.final_year || null,
          finalVolume: r.final_volume || null,
          finalIssue: r.final_issue || null,
          finalPages: r.final_pages || null,
          sourceType: "Journal",
        },
      });
      discInserted++;
    }
  }
  console.log(`  ${discEnriched} enriched, ${discInserted} newly inserted from discontinued list.`);

  const totalSources = await db.journal.count();
  await db.datasetImport.create({
    data: {
      fileName: "ext_list_Jul_2026.xlsx",
      label: DATASET_LABEL,
      totalSources,
      added: totalSources,
      removed: 0,
      statusChanged: 0,
      publisherChanged: 0,
    },
  });

  console.log(`Scopus dataset seeding complete. Total journals in database: ${totalSources}`);
}

if (require.main === module) {
  seedScopus()
    .catch((e) => {
      console.error(e);
      process.exit(1);
    })
    .finally(async () => {
      await db.$disconnect();
    });
}
