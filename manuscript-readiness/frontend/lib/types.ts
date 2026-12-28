/** Shapes returned by the backend (only the fields the UI uses). */

export interface Option {
  value: string;
  label: string;
}

export interface Meta {
  app_name: string;
  locales: string[];
  article_types: Option[];
  section_kinds: Option[];
  relabel_kinds: Option[];
  declaration_kinds: Option[];
  modules: { code: string; name: string; phase: number }[];
  max_journals_per_run: number;
  max_batch_size: number;
  max_upload_mb: number;
  upload_extensions: string[];
  retention_days: number;
  password_min_length: number;
  config_hash: string;
  notices: { pre_run: string; similarity: string; style: string; heuristic: string };
}

export interface Section {
  kind: string;
  label: string;
  heading_par: number | null;
  start_par: number;
  end_par: number;
  confidence: number;
  detected_by: string;
}

export interface Structure {
  title: string | null;
  language: string;
  language_confidence: number;
  structure_confidence: number;
  citation_style: string | null;
  citations: number;
  references: number;
  keywords: string[];
  word_counts: Record<string, number>;
  sections: Section[];
}

export interface Manuscript {
  id: string;
  filename: string;
  version_group_id: string;
  version_no: number;
  word_count: number;
  language: string;
  uploaded_at: string;
  expires_at: string;
  deleted: boolean;
  structure?: Structure;
  headings?: { par_index: number; text: string; kind: string }[];
}

export interface ProfileSummary {
  id: string;
  journal_name: string;
  publisher: string | null;
  issn_print: string | null;
  issn_online: string | null;
  visibility: "private" | "shared";
  connector_status: string | null;
  last_fetched_at: string | null;
  last_verified_date: string | null;
  stale: boolean;
  mine: boolean;
  current_version_id: string;
  updated_at: string;
}

export interface Progress {
  module: string;
  name: string;
  status: string;
  status_label: string;
  issues: number | null;
  done?: number | null;
  total?: number | null;
  error: string | null;
}

export interface RunSummary {
  id: string;
  manuscript_id: string;
  status: "queued" | "running" | "done" | "failed";
  article_type: string;
  report_language: string;
  created_at: string;
  finished_at: string | null;
  error: string | null;
  journals: { target_id: string; journal_name: string; profile_id: string; profile_version: number; overall_score: number | null }[];
  progress: Progress[];
  content_purged: boolean;
  manuscript_file_type: "docx" | "pdf" | "latex";
  manuscript_version_no: number;
  author_names: string[];
  previous_run_id: string | null;
  batch: { id: string; name: string | null; label: string | null } | null;
}

export interface Issue {
  id: string;
  module: string;
  module_name: string;
  rule_code: string;
  evidence_type: string;
  evidence_label: string;
  severity: "Critical" | "Major" | "Minor" | "Suggestion";
  severity_label: string;
  certainty: string;
  certainty_label: string;
  category: string;
  category_label: string;
  location: {
    section: string | null;
    paragraph_index: number | null;
    char_start: number | null;
    char_end: number | null;
    quote: string | null;
    page: number | null;
  };
  section_name: string;
  page_label: string | null;
  where: string | null;
  status: "Open" | "Fixed" | "Ignored";
  status_label: string;
  ignore_reason: string | null;
  profile_field: string | null;
  profile_provenance: { method?: string; url?: string | null; retrieved_at?: string | null; confidence?: string } | null;
  title: string;
  problem: string;
  why_it_matters: string;
  suggested_fix: string;
  prompt_version?: string | null;
  suggested_rewrite?: string;
  suggested_rewrite_label?: string;
}

export interface QuotedComment {
  text: string;
  quote: string;
  quote_unverified: boolean;
  par_index: number | null;
}

export interface ThreadCell {
  stage: string;
  stage_label: string;
  status: "clear" | "weak" | "missing" | "not_applicable" | "not_assessed";
  status_label: string;
  summary: string;
  quote: string;
  quote_unverified: boolean;
  link_to_next: "linked" | "weak" | "broken" | "none";
  link_label: string;
  note: string;
}

export interface GoldenThread {
  stages: { key: string; label: string }[];
  rows: { label: string; cells: ThreadCell[]; problems: number }[];
  missing: number;
  broken: number;
  weak: number;
  summary: string;
  legend: { legend_clear: string; legend_weak: string; legend_missing: string };
}

export interface JournalFit {
  status: string;
  status_label: string;
  reason?: string | null;
  reason_label: string | null;
  fit?: "Strong" | "Moderate" | "Weak";
  fit_label?: string;
  reasons?: QuotedComment[];
  scope_phrases_matched?: string[];
  dropped_label?: string | null;
  source_label?: string;
  notice?: string;
  journal_name?: string;
}

export interface ReviewerReport {
  title: string;
  summary: string;
  major: QuotedComment[];
  minor: QuotedComment[];
}

export interface AIReview {
  available: boolean;
  reason?: string | null;
  reason_label?: string | null;
  not_run?: string;
  provider?: string;
  model?: string;
  notice?: string;
  modules?: Record<string, string>;
  golden_thread?: GoldenThread | null;
  contribution?: {
    contribution_stated: boolean;
    contribution_quote: string;
    quote_unverified: boolean;
    beyond_context_only: boolean;
    stated_label: string;
    beyond_label: string;
  } | null;
  simulated_review?: {
    label: string;
    editor: { title: string; desk_reject_risk: "Low" | "Medium" | "High"; risk_label: string | null; reasons: QuotedComment[] };
    reviewer_1: ReviewerReport;
    reviewer_2: ReviewerReport;
  } | null;
  journal_fit: JournalFit;
  method_checklists?: string[];
  unlocated?: { count: number; mode: string; label: string | null };
  usage: { calls: number; tokens_in: number; tokens_out: number; cost_usd: number | null; line: string | null };
  labels: Record<string, string>;
  content_purged?: boolean;
}

export interface Category {
  category: string;
  label: string;
  weight: number;
  status: string;
  status_label: string;
  score: number | null;
  open_issues: Record<string, number>;
}

export interface ComplianceRow {
  requirement: string;
  field: string;
  label: string;
  result: string;
  result_label: string;
  profile_value: unknown;
  profile_value_label?: string | null;
  issue_ids: string[];
  provenance: { method: string; url: string | null; confidence: string; confirmed_by_user: boolean; retrieved_at: string | null };
}

export interface Report {
  report_language: string;
  run: {
    id: string;
    status: string;
    article_type_label: string;
    content_purged: boolean;
    config_hash: string;
    manuscript: { id: string; version_no: number; deleted: boolean; file_type: "docx" | "pdf" | "latex" };
  };
  target_id: string;
  ai_review?: AIReview;
  journal: {
    journal_name: string;
    publisher: string | null;
    issn_print: string | null;
    issn_online: string | null;
    homepage_url: string | null;
    peer_review_type: string | null;
    reference_style: string | null;
    profile_version: number;
    profile_version_id: string;
    last_verified_date: string | null;
    verified_by: string | null;
    stale: boolean | null;
    stale_warning: string | null;
    source_label: string;
    indexing: IndexingCheck[];
    metrics: Metric[];
    open_access: { is_oa: boolean | null; in_doaj: boolean | null; apc_note: string | null };
    provenance?: Record<string, { source_sentence?: string | null; url?: string | null; retrieved_at?: string | null; method?: string }>;
    source_pages: SourcePage[];
    fields_marked_check: string[];
    fields_marked_check_labels: string[];
    legitimacy_warnings: LegitimacyWarning[];
    connector_status: string | null;
    connector_status_label: string;
    blocked_sites: string[];
  };
  score: {
    overall: number | null;
    categories: Category[];
    explanation: string;
    heuristic_notice: string;
    method: { deductions: Record<string, number>; certainty_factor: Record<string, number>; max_counted_per_rule_code: number };
  };
  fix_before_submitting: Issue[];
  issues: Issue[];
  compliance: ComplianceRow[];
  reference_stats: ReferenceStatsData | null;
  reference_verification: ReferenceVerification;
  structure: Structure | null;
  progress: Progress[];
  notices: string[];
  not_available: { feature: string; label: string; phase: number; status: string }[];
  filters: { severities: string[]; modules: string[]; sections: string[] };
  checklist: Checklist;
}

// ---------------------------------------------------------------- Phase 2: journal connector

export interface IndexingCheck {
  index: string;
  label: string;
  status: "listed" | "not_listed" | "not_checked" | "error";
  status_label: string;
  reason?: string | null;
  reason_label?: string | null;
  source?: string | null;
  url?: string | null;
  retrieved_at?: string | null;
}

export interface Metric {
  name: string;
  value: string | number | null;
  year?: number | null;
  source?: string | null;
  retrieved_at?: string | null;
}

export interface SourcePage {
  url: string;
  page_type: string;
  retrieved_at: string | null;
  content_hash?: string | null;
  access_status?: string | null;
  found_by?: string | null;
}

export interface LegitimacyWarning {
  key: string;
  message: string;
  source?: string | null;
  url?: string | null;
  retrieved_at?: string | null;
}

export interface JournalCandidate {
  title: string | null;
  publisher: string | null;
  issn_print: string | null;
  issn_online: string | null;
  issn_l: string | null;
  issns: string[];
  homepage_url: string | null;
  is_oa: boolean | null;
  is_in_doaj: boolean | null;
  is_ojs: boolean | null;
  openalex_id: string | null;
  sources: string[];
  warnings: string[];
  exact_title: boolean;
  existing_profile_id: string | null;
  existing_profile_shared: boolean;
}

export interface SearchResult {
  query: string;
  issn_query: string | null;
  candidates: JournalCandidate[];
  must_choose: boolean;
}

export interface JobStep {
  step: string;
  status: string;
  at?: string;
  [key: string]: unknown;
}

export interface ConnectorJob {
  id: string;
  profile_id: string;
  kind: string;
  status: "queued" | "running" | "done" | "failed";
  outcome: string | null;
  error_key: string | null;
  steps: JobStep[];
  created_at: string;
  finished_at: string | null;
}

export interface ConnectorStatus {
  connector_configured: boolean;
  ai: { available: boolean; provider: string; model: string | null; reason: string | null };
  scopus_api: boolean;
  clarivate_api: boolean;
  openalex_key: boolean;
  lists: { list_type: string; file_name: string; file_date: string | null; loaded_at: string; row_count: number }[];
  max_journals_per_run: number;
  refresh_days: number;
}

export interface FetchedPageRow {
  url: string;
  page_type: string;
  found_by: string | null;
  access_status: string;
  http_status: number | null;
  reason: string | null;
  retrieved_at: string | null;
  content_hash: string | null;
  words: number;
  title: string | null;
}

export interface SourcesResponse {
  connector_status: string;
  last_fetched_at: string | null;
  refresh_due: boolean;
  job: ConnectorJob | null;
  pages: FetchedPageRow[];
}

export interface RequirementRow {
  field: string;
  kind: string;
  value: unknown;
  state: "auto" | "check" | "confirmed" | "manual" | "template" | "database" | "not_stated" | "not_extracted" | "not_provided";
  confidence: "High" | "Medium" | "Low" | null;
  confirmed_by_user: boolean;
  method: string | null;
  source_sentence: string | null;
  url: string | null;
  retrieved_at: string | null;
  notes: string[];
}

export interface RequirementsResponse {
  profile_id: string;
  connector_status: string;
  guidelines_read: boolean;
  extraction: { prompt_version: string; model: string | null; at: string } | null;
  rows: RequirementRow[];
}

export interface ProfileChangeSet {
  id: string;
  detected_at: string;
  to_version_id: string;
  changes: { field: string; old: unknown; new: unknown; kind: string; source_sentence: string | null; url: string | null }[];
}

export interface AppNotification {
  id: string;
  kind: string;
  params: { profile_id?: string; journal_name?: string; change_id?: string; fields?: string[] };
  created_at: string;
}

export interface TemplateInfo {
  id: string;
  label: string;
  fields: string[];
  note: string | null;
}

export interface ComparisonChange {
  key: string;
  params: Record<string, unknown>;
  certainty: "required" | "check";
  requirement: string;
  label: string;
}

export interface ComparisonRow {
  rank: number;
  target_id: string;
  journal_name: string;
  publisher: string | null;
  profile_id: string;
  profile_version: number;
  overall_score: number | null;
  indexing: IndexingCheck[];
  metrics: Metric[];
  warnings: LegitimacyWarning[];
  open_access: { is_oa: boolean | null; in_doaj: boolean | null; apc_note: string | null };
  scope_fit: { status: string; label: string; fit?: string; rank?: number; reason_label?: string | null; phrases?: string[] };
  compliance_counts: Record<string, number>;
  changes: ComparisonChange[];
  changes_required: number;
  changes_to_check: number;
  effort_points: number;
  effort: "Low" | "Medium" | "High";
  effort_label: string;
  last_verified_date: string | null;
}

export interface Comparison {
  run_id: string;
  journals: ComparisonRow[];
  notice: string;
  effort_explanation: string;
}

// ---------------------------------------------------------------- Phase 3: references

export interface ReferenceStatsData {
  total: number;
  with_year: number;
  current_year?: number;
  recent: Record<string, { from_year: number; to_year: number; count: number; pct: number | null }>;
  types: Record<string, { count: number; pct: number | null }>;
  type_source?: { database: number; reference_text: number };
  self_citations: { count: number; pct: number | null } | null;
  target_journal_references: number | null;
  year_histogram: Record<string, number>;
}

export type RefStatus = "verified" | "minor_mismatch" | "doi_missing" | "not_found" | "not_checked";

export interface RefRecord {
  source: string;
  source_label: string | null;
  title: string | null;
  authors: string[];
  more_authors: boolean;
  year: number | null;
  container: string | null;
  doi: string | null;
  doi_url: string | null;
  record_url: string | null;
  retrieved_at: string | null;
}

export interface RefRow {
  ref_index: number;
  number: number;
  reference: string | null;
  status: RefStatus;
  status_label: string;
  summary: string;
  found_in: string | null;
  record: RefRecord | null;
  closest: RefRecord | null;
  differences: { field: string; field_label: string; reference: string | null; database: string | null }[];
  doi_problem: string | null;
  doi_problem_label: string | null;
  suggested_doi: string | null;
  suggested_doi_url: string | null;
  retraction: {
    status: "retracted" | "expression_of_concern" | "corrected";
    status_label: string;
    source_label: string | null;
    notices: {
      type: string;
      label: string;
      date: string | null;
      notice_doi: string | null;
      notice_url: string | null;
      source_label: string | null;
    }[];
  } | null;
  checked_at: string;
}

export interface ReferenceVerification {
  title: string;
  intro: string;
  not_found_label: string;
  status_labels: Record<RefStatus, string>;
  retraction_labels: Record<string, string>;
  available: boolean;
  reason: string | null;
  checked_at?: string;
  counts: Partial<Record<RefStatus, number>>;
  retractions: Record<string, number>;
  rows: RefRow[];
}

// ---------------------------------------------------------------- Phase 5: checklist and version comparison

export interface ChecklistItem {
  id: string;
  label: string;
  guidance: string;
  status: string;
  status_label: string;
  required_label: string;
  done: boolean;
  note: string;
  details: string[];
  quote: string | null;
  par_index: number | null;
  points: { text: string; quote?: string | null }[];
  declaration_label?: string;
}

export interface Checklist {
  title: string;
  intro: string;
  done_label: string;
  note_label: string;
  available: boolean;
  reason_label?: string;
  items: ChecklistItem[];
  progress_label?: string;
}

export interface ScoreDelta {
  before: number | null;
  after: number | null;
  change: number | null;
  direction: "up" | "down" | "same" | "unknown";
}

export interface ComparedIssue extends Issue {
  earlier_status?: string;
  earlier_status_label?: string;
  earlier_ignore_reason?: string | null;
  details_changed?: boolean;
}

export interface JournalVersionComparison {
  profile_id: string;
  journal_name: string;
  earlier_target_id: string;
  later_target_id: string;
  score: ScoreDelta;
  categories: (ScoreDelta & { category: string; label: string })[];
  fixed: ComparedIssue[];
  still_open: ComparedIssue[];
  new: ComparedIssue[];
  counts: { fixed: number; still_open: number; new: number };
  summary: string;
  notes: string[];
}

export interface ReviewInfo {
  run_id: string;
  created_at: string;
  manuscript_id: string;
  version_no: number;
  version_group_id: string;
  content_purged: boolean;
}

export interface VersionComparison {
  earlier: ReviewInfo;
  later: ReviewInfo;
  journals: JournalVersionComparison[];
  only_in_earlier: string[];
  only_in_later: string[];
  notices: string[];
  labels: Record<string, string>;
}

export interface VersionGroup {
  version_group_id: string;
  filename: string;
  latest_upload: string;
  versions: {
    manuscript_id: string;
    version_no: number;
    filename: string;
    uploaded_at: string;
    deleted: boolean;
    runs: { run_id: string; created_at: string; journals: { profile_id: string; journal_name: string; overall_score: number | null }[] }[];
  }[];
}

// ------------------------------------------------------------------------------------------ Phase 6: accounts

export interface Account {
  id: string;
  email: string;
  role: "user" | "master_admin";
  display_name: string | null;
  locale: string;
  email_verified: boolean;
  email_notifications: boolean;
  monthly_ai_limit_usd: number | null;
  ai_spent_this_month_usd: number;
  created_at: string | null;
}

export interface AdminOverview {
  users: number;
  active_users: number;
  admins: number;
  manuscripts_stored: number;
  runs_this_month: number;
  ai_cost_this_month_usd: number | null;
  ai_prices_configured: boolean;
  shared_profiles: number;
  month_start: string;
  email_delivery: "smtp" | "outbox";
  contact_email_set: boolean;
  retention_days: number;
}

export interface AdminUser {
  id: string;
  email: string;
  display_name: string | null;
  role: "user" | "master_admin";
  is_active: boolean;
  email_verified: boolean;
  has_password: boolean;
  created_at: string | null;
  last_login_at: string | null;
  monthly_ai_limit_usd: number | null;
  ai_spent_this_month_usd: number;
  manuscripts_stored: number;
  runs_this_month: number;
}

export interface UsageRow {
  user_id: string;
  email: string | null;
  month: string;
  runs: number;
  words: number;
  ai_calls: number;
  ai_failed_calls: number;
  tokens_in: number;
  tokens_out: number;
  ai_cost_usd: number;
  cost_known: boolean;
}

export interface UsageReport {
  since: string;
  rows: UsageRow[];
  modules_this_month: { module: string; calls: number; tokens_in: number; tokens_out: number; ai_cost_usd: number }[];
}

export interface LibraryProfile {
  id: string;
  journal_name: string;
  publisher: string | null;
  issn_print: string | null;
  issn_online: string | null;
  last_verified_date: string | null;
  age_days: number | null;
  older_than_12_months: boolean;
  refresh_due: boolean;
}

export interface LibraryView {
  profiles: LibraryProfile[];
  last_refresh: {
    started_at: string | null;
    finished_at: string | null;
    results: { scope?: string; journals?: { journal_name: string; reached: boolean; outcome?: string | null }[] } | null;
  } | null;
}

export interface IndexingListView {
  id: string;
  list_type: string;
  file_name: string;
  file_date: string | null;
  loaded_at: string | null;
  row_count: number;
  source_note: string | null;
  active: boolean;
}

export interface IndexingListsView {
  types: { list_type: string; label: string | null; where: string | null }[];
  lists: IndexingListView[];
}

export interface AdminSetting {
  key: string;
  group: "general" | "services" | "ai" | "limits";
  kind: "text" | "email" | "secret" | "int" | "float" | "choice";
  choices: string[];
  minimum: number | null;
  maximum: number | null;
  source: "admin" | "env" | "default" | "unset";
  is_set: boolean;
  updated_at: string | null;
  value?: string | number | null;
}

export interface ConfigFileInfo {
  name: string;
  bytes: number;
  modified_at: string;
  writable: boolean;
}

export interface ConfigFileView {
  name: string;
  text: string;
  sha256: string;
  history: { id: string; saved_at: string }[];
}

export interface AuditEntry {
  id: string;
  created_at: string | null;
  actor_email: string | null;
  action: string;
  target_type: string | null;
  target_id: string | null;
  details: Record<string, unknown> | null;
  ip: string | null;
}

/** Phase 7: batch review for supervisors. */
export interface BatchListItem {
  id: string;
  name: string | null;
  created_at: string;
  report_language: string;
  total: number;
  finished: number;
  journals: string[];
}

export interface BatchManuscript {
  run_id: string;
  manuscript_id: string;
  label: string;
  filename: string | null;
  file_type: "docx" | "pdf" | "latex";
  word_count: number | null;
  language: string;
  article_type: string;
  article_type_label: string;
  status: "queued" | "running" | "done" | "failed";
  status_label: string;
  progress: number;
  error: string | null;
  deleted: boolean;
}

export interface BatchRow {
  run_id: string;
  target_id: string;
  label: string;
  status: string;
  overall_score: number | null;
  categories: Record<string, number | null>;
  fix_before_submitting: number | null;
  severity_counts: Record<string, number> | null;
  compliance: Record<string, number> | null;
}

export interface BatchCommonIssue {
  rule_code: string;
  module: string;
  module_name: string;
  label: string;
  severity: "Critical" | "Major" | "Minor" | "Suggestion";
  severity_label: string;
  evidence_type: string;
  manuscript_count: number;
  occurrences: number;
}

export interface BatchJournal {
  position: number;
  journal_name: string | null;
  profile_id: string | null;
  rows: BatchRow[];
  reviewed: number;
  common_issues: BatchCommonIssue[];
}

export interface Batch {
  id: string;
  name: string;
  report_language: string;
  created_at: string;
  total: number;
  finished: number;
  status: "running" | "done";
  manuscripts: BatchManuscript[];
  journals: BatchJournal[];
  category_labels: Record<string, string>;
  severity_labels: Record<string, string>;
  notices: string[];
}
