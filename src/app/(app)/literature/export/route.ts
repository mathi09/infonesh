import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { NextResponse } from "next/server";

function csvEscape(v: unknown) {
  const s = v === null || v === undefined ? "" : String(v);
  return `"${s.replace(/"/g, '""')}"`;
}

export async function GET() {
  const user = await requireUser();
  const items = await db.literatureItem.findMany({ where: { userId: user.id }, orderBy: { createdAt: "desc" } });

  const headers = [
    "Article Title", "Authors", "Year", "Journal", "DOI", "Objective", "Theory", "Variables",
    "Method", "Sample", "Country", "Findings", "Limitations", "Research Gaps",
  ];
  const rows = items.map((i) => [
    i.articleTitle, i.authors, i.year, i.journal, i.doi, i.objective, i.theory, i.variables,
    i.method, i.sample, i.country, i.findings, i.limitations, i.gaps,
  ]);

  const csv = [headers.map(csvEscape).join(","), ...rows.map((r) => r.map(csvEscape).join(","))].join("\n");

  return new NextResponse(csv, {
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": `attachment; filename="literature-matrix.csv"`,
    },
  });
}
