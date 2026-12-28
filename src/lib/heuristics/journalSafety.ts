import type { Journal } from "@prisma/client";

export interface SafetyAssessment {
  level: "Low Risk" | "Verify Carefully" | "High Risk";
  tone: "success" | "warning" | "danger";
  reasons: string[];
}

export function assessJournalSafety(journal: Journal): SafetyAssessment {
  const reasons: string[] = [];

  if (journal.status === "Inactive") {
    reasons.push("Listed as Inactive/Discontinued in the imported Scopus dataset.");
    return { level: "High Risk", tone: "danger", reasons };
  }

  let cautionPoints = 0;

  if (journal.status === "Newly Accepted") {
    cautionPoints += 2;
    reasons.push("Newly accepted title — still being processed for full Scopus indexing.");
  } else if (journal.status === "Unknown") {
    cautionPoints += 2;
    reasons.push("Status could not be confirmed from the imported dataset.");
  } else {
    reasons.push("Currently listed Active in the imported Scopus dataset.");
  }

  if (journal.titleHistory) {
    cautionPoints += 1;
    reasons.push(`Title history indicates a change: "${journal.titleHistory}".`);
  }

  if (!journal.issn && !journal.eissn) {
    cautionPoints += 1;
    reasons.push("No ISSN/EISSN recorded — verify identity carefully before submission.");
  }

  if (!journal.publisher) {
    cautionPoints += 1;
    reasons.push("Publisher not recorded in the imported dataset.");
  }

  if (cautionPoints === 0) {
    reasons.push("Consistent ISSN/EISSN, publisher and coverage records.");
    return { level: "Low Risk", tone: "success", reasons };
  }

  if (cautionPoints <= 2) {
    return { level: "Low Risk", tone: "success", reasons };
  }

  return { level: "Verify Carefully", tone: "warning", reasons };
}
