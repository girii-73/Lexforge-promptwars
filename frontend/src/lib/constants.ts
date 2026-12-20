export const HEALTH_POLL_TIMEOUT_MS = 8_000;
export const HEALTH_MAX_WAIT_SECONDS = 45;
export const HEALTH_RETRY_DELAYS_MS = [2_000, 3_500, 5_000, 6_500, 8_000] as const;

export const DEFAULT_CHECKPOINT_DELAY_SECONDS = 0.6;
export const INITIAL_ITEMS_PER_TAB = 3;
export const MAX_PREVIEW_QUOTE_CHARS = 240;
export const MAX_MID_RUN_SUMMARY_CHARS = 200;
export const MAX_QUERY_PREVIEW_CHARS = 90;
export const MIN_FEATURE_DESCRIPTION_CHARS = 10;
export const MAX_UPLOAD_SIZE_LABEL = "5 MiB";

export const GITHUB_REPO_URL = "https://github.com/girii-73/Lexforge-promptwars";

/** Generic obligation topic labels mirrored directly from backend/data/taxonomy.json. */
export const TAXONOMY_TOPICS = [
  "Erasure & Deletion",
  "Statutory Record Retention",
  "Breach & Incident Notification",
  "Data Localization & In-Region Storage",
  "Cross-Border Transfer Restrictions",
  "Regulator & Supervisory Audit Access",
  "Children & Minor Consent",
  "AI & Emotion Recognition Restrictions",
  "Consent & Third-Party Disclosure Controls",
] as const;

export const WIZARD_STEPS = [
  { id: 1, label: "Describe feature" },
  { id: 2, label: "Jurisdictions & sector" },
  { id: 3, label: "Review & run" },
] as const;

export const RESULT_TABS = [
  { id: "conflicts", label: "Conflicts" },
  { id: "workarounds", label: "Workarounds" },
  { id: "specs", label: "Specs" },
  { id: "citations", label: "Citations" },
  { id: "amendments", label: "Amendments" },
] as const;

export type ResultTabId = (typeof RESULT_TABS)[number]["id"];
