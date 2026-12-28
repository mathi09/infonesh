export const ROLES = {
  SYSTEM_ADMIN: "SYSTEM_ADMIN",
  UNIVERSITY_ADMIN: "UNIVERSITY_ADMIN",
  FACULTY_ADMIN: "FACULTY_ADMIN",
  SUPERVISOR: "SUPERVISOR",
  RESEARCHER: "RESEARCHER",
  STUDENT: "STUDENT",
} as const;

export type Role = (typeof ROLES)[keyof typeof ROLES];

export const ROLE_LABELS: Record<Role, string> = {
  SYSTEM_ADMIN: "System Administrator",
  UNIVERSITY_ADMIN: "University Administrator",
  FACULTY_ADMIN: "Faculty / Research Centre Administrator",
  SUPERVISOR: "Professor / Research Supervisor",
  RESEARCHER: "Researcher / Lecturer",
  STUDENT: "Postgraduate Student",
};

export const ALL_ROLES: Role[] = [
  "RESEARCHER",
  "SUPERVISOR",
  "STUDENT",
  "FACULTY_ADMIN",
  "UNIVERSITY_ADMIN",
  "SYSTEM_ADMIN",
];

export const ADMIN_ROLES: Role[] = ["SYSTEM_ADMIN", "UNIVERSITY_ADMIN", "FACULTY_ADMIN"];

export const PROJECT_STATUSES = [
  "IDEA",
  "PROPOSAL",
  "ACTIVE",
  "DATA_COLLECTION",
  "ANALYSIS",
  "WRITING",
  "COMPLETED",
  "ON_HOLD",
] as const;

export const PROJECT_STATUS_LABELS: Record<string, string> = {
  IDEA: "Idea",
  PROPOSAL: "Proposal",
  ACTIVE: "Active",
  DATA_COLLECTION: "Data Collection",
  ANALYSIS: "Analysis",
  WRITING: "Writing",
  COMPLETED: "Completed",
  ON_HOLD: "On Hold",
};

export const MANUSCRIPT_STATUSES = [
  "DRAFT",
  "INTERNAL_REVIEW",
  "READY_TO_SUBMIT",
  "SUBMITTED",
  "EDITOR_REVIEW",
  "PEER_REVIEW",
  "MAJOR_REVISION",
  "MINOR_REVISION",
  "ACCEPTED",
  "PUBLISHED",
  "REJECTED",
] as const;

export const MANUSCRIPT_STATUS_LABELS: Record<string, string> = {
  DRAFT: "Draft",
  INTERNAL_REVIEW: "Internal Review",
  READY_TO_SUBMIT: "Ready to Submit",
  SUBMITTED: "Submitted",
  EDITOR_REVIEW: "Editor Review",
  PEER_REVIEW: "Peer Review",
  MAJOR_REVISION: "Major Revision",
  MINOR_REVISION: "Minor Revision",
  ACCEPTED: "Accepted",
  PUBLISHED: "Published",
  REJECTED: "Rejected",
};

export const GRANT_STATUSES = [
  "IDEA",
  "DRAFT",
  "SUBMITTED",
  "UNDER_EVALUATION",
  "APPROVED",
  "REJECTED",
  "ACTIVE",
  "COMPLETED",
] as const;

export const SUPERVISION_STAGES = [
  "RESEARCH_IDEA",
  "PROPOSAL",
  "LITERATURE_REVIEW",
  "FRAMEWORK",
  "METHODOLOGY",
  "PROPOSAL_DEFENCE",
  "ETHICS",
  "DATA_COLLECTION",
  "ANALYSIS",
  "THESIS_DRAFT",
  "PUBLICATION",
  "VIVA",
  "GRADUATION",
] as const;

export const SUPERVISION_STAGE_LABELS: Record<string, string> = {
  RESEARCH_IDEA: "Research Idea",
  PROPOSAL: "Proposal",
  LITERATURE_REVIEW: "Literature Review",
  FRAMEWORK: "Framework",
  METHODOLOGY: "Methodology",
  PROPOSAL_DEFENCE: "Proposal Defence",
  ETHICS: "Ethics",
  DATA_COLLECTION: "Data Collection",
  ANALYSIS: "Analysis",
  THESIS_DRAFT: "Thesis Draft",
  PUBLICATION: "Publication",
  VIVA: "Viva",
  GRADUATION: "Graduation",
};

export const IP_STATUSES = ["IDEA", "APPLICATION", "PENDING", "REGISTERED", "COMMERCIALISED"] as const;

export const PUBLICATION_TYPES = [
  "JOURNAL_ARTICLE",
  "CONFERENCE_PAPER",
  "BOOK",
  "BOOK_CHAPTER",
  "POLICY_PAPER",
  "TECHNICAL_REPORT",
  "TEACHING_CASE",
] as const;

export const PUBLICATION_TYPE_LABELS: Record<string, string> = {
  JOURNAL_ARTICLE: "Journal Article",
  CONFERENCE_PAPER: "Conference Paper",
  BOOK: "Book",
  BOOK_CHAPTER: "Book Chapter",
  POLICY_PAPER: "Policy Paper",
  TECHNICAL_REPORT: "Technical Report",
  TEACHING_CASE: "Teaching Case",
};

export const INDEXING_TYPES = ["SCOPUS", "WOS", "OTHER_INDEXED", "NON_INDEXED"] as const;

export const SDGS: { number: number; title: string }[] = [
  { number: 1, title: "No Poverty" },
  { number: 2, title: "Zero Hunger" },
  { number: 3, title: "Good Health and Well-being" },
  { number: 4, title: "Quality Education" },
  { number: 5, title: "Gender Equality" },
  { number: 6, title: "Clean Water and Sanitation" },
  { number: 7, title: "Affordable and Clean Energy" },
  { number: 8, title: "Decent Work and Economic Growth" },
  { number: 9, title: "Industry, Innovation and Infrastructure" },
  { number: 10, title: "Reduced Inequalities" },
  { number: 11, title: "Sustainable Cities and Communities" },
  { number: 12, title: "Responsible Consumption and Production" },
  { number: 13, title: "Climate Action" },
  { number: 14, title: "Life Below Water" },
  { number: 15, title: "Life on Land" },
  { number: 16, title: "Peace, Justice and Strong Institutions" },
  { number: 17, title: "Partnerships for the Goals" },
];

export const DATASET_LABEL = "Scopus Sources List imported July 2026";
export const DATASET_UPDATE_DATE = "31 July 2026";

export const AI_VERIFICATION_NOTICE =
  "Verification Required: AI-generated academic claims, citations and references must be checked against original scholarly sources before use. AI assists — the researcher decides.";

export const SCOPUS_RECONFIRM_NOTICE =
  "Journal indexing status should be reconfirmed using the latest official Scopus Sources information before making publication or payment decisions.";
