export type Sector = "fintech" | "health" | "edtech" | "ai" | "telecom" | "general";

export type ConflictType = "direct_contradiction" | "stricter_overlap" | "ambiguity_gap";

export type Severity = "critical" | "high" | "medium" | "low";

export type ObligationStatus =
  | "prohibited_or_high_risk"
  | "restricted"
  | "conditional"
  | "compliant_with_controls"
  | "not_found";

export interface JurisdictionConfig {
  code: string;
  name: string;
  section_count: number;
  instruments: string[];
}

export interface SectorOption {
  value: Sector;
  label: string;
}

export interface PresetScenario {
  id: string;
  title: string;
  description: string;
  feature_description: string;
  jurisdictions: string[];
  sector: Sector;
}

export interface AmendmentPreset {
  id: string;
  label: string;
  description: string;
  target_section_id: string;
  operation: "modify" | "insert" | "repeal";
  new_text: string;
}

export interface CorpusAttribution {
  instrument: string;
  jurisdiction: string;
  source_url: string;
  attribution: string;
  retrieved_at: string;
  source_sha256: string;
}

export interface ConfigResponse {
  disclaimer: string;
  corpus_source: string;
  corpus_section_count: number;
  jurisdictions: JurisdictionConfig[];
  sectors: SectorOption[];
  presets: PresetScenario[];
  amendment_presets: AmendmentPreset[];
  attributions: CorpusAttribution[];
  max_feature_chars: number;
  provider_mode: string;
}

export interface AnalysisRequest {
  feature_description: string;
  jurisdictions: string[];
  sector: Sector;
}

export interface FeatureProfile {
  summary: string;
  data_categories: string[];
  data_flows: string[];
  purposes: string[];
  user_groups: string[];
  minimum_user_age: number | null;
  cross_border_transfers: boolean;
  transfer_destinations: string[];
  ai_use: boolean;
  ai_capabilities: string[];
  retention_period_days: number | null;
  retention_label: string;
  security_signals: string[];
  feature_facts: string[];
  extraction_confidence: number;
}

export interface RetrievalLogEntry {
  query: string;
  jurisdiction: string | null;
  section_ids_returned: string[];
}

export interface CitationSpanRef {
  section_id: string;
  jurisdiction: string;
  instrument: string;
  section_number: string;
  char_start: number;
  char_end: number;
  verbatim_quote: string;
  source_url: string;
}

export interface CitationAuditEntry {
  item_type: "obligation" | "conflict" | "workaround" | "requirement" | "agent_claim";
  item_id: string;
  section_id: string;
  status: "verified" | "rejected";
  reason: string;
  quote_preview: string;
}

export interface ObligationMatrixEntry {
  jurisdiction: string;
  jurisdiction_name: string;
  section_id: string;
  instrument: string;
  section_number: string;
  topic: string;
  status: ObligationStatus;
  applicability_rationale: string;
  citation: CitationSpanRef;
}

export interface ClauseMatrixCell {
  clause_a_id: string;
  clause_b_id: string;
  section_a_id: string;
  section_b_id: string;
  jurisdiction_a: string;
  jurisdiction_b: string;
  relation: "conflict" | "compatible" | "not_applicable" | "unknown";
  conflict_id: string | null;
}

export interface ProofPremise {
  premise_number: number;
  kind: "verbatim_clause" | "feature_fact";
  text: string;
  section_id?: string | null;
  verbatim_quote?: string | null;
  source_url?: string | null;
}

export interface ConflictProof {
  premises: ProofPremise[];
  derivation_steps: string[];
  conclusion: string;
}

export interface ConflictItem {
  id: string;
  title: string;
  conflict_type: ConflictType;
  severity: Severity;
  jurisdictions: string[];
  clause_a_id: string;
  clause_b_id: string;
  ontology_rule_id: string;
  citations: CitationSpanRef[];
  proof: ConflictProof;
  confidence: number;
  dependency_section_ids: string[];
}

export interface WorkaroundProposal {
  id: string;
  rank: number;
  status: "supported" | "irreducible_conflict";
  strategy_kind: string;
  title: string;
  summary: string;
  addresses_conflict_ids: string[];
  citations: CitationSpanRef[];
  implementation_steps: string[];
  trade_offs: string[];
  residual_risk: Severity;
  engineering_effort: "low" | "medium" | "high";
  effectiveness_score: number;
  dependency_section_ids: string[];
}

export interface RightsGuardEntry {
  right_id: string;
  topic: string;
  mandatory_section_id: string;
  mandatory_quote: string;
  parsed_limit_hours: number | null;
  target_item_id: string;
  target_type: "workaround" | "requirement";
  decision: "passed" | "rejected" | "rewritten";
  reason: string;
}

export interface ArchitectureComponent {
  id: string;
  name: string;
  zone: string;
  purpose: string;
  controls: string[];
}

export interface DataFlowEdge {
  source: string;
  target: string;
  data_class: string;
  safeguard: string;
}

export interface CompliantArchitectureSpec {
  version: number;
  residency_zones: string[];
  components: ArchitectureComponent[];
  data_flows: DataFlowEdge[];
  mermaid_diagram: string;
}

export interface PolicyRequirement {
  req_id: string;
  title: string;
  requirement_text: string;
  citations: CitationSpanRef[];
  linked_conflict_ids: string[];
  linked_workaround_ids: string[];
  strictest_time_bound_hours: number | null;
  dependency_section_ids: string[];
  version_created: number;
}

export interface AmendmentInput {
  id: string;
  target_section_id: string;
  operation: "modify" | "insert" | "repeal";
  new_text: string;
  label: string;
  jurisdiction?: string;
  instrument?: string;
  section_number?: string;
}

export interface SpecDiff {
  from_version: number;
  to_version: number;
  amendment: AmendmentInput;
  label: string;
  impacted_section_ids: string[];
  impacted_item_ids: string[];
  unaffected_item_ids: string[];
  new_conflict_ids: string[];
  resolved_conflict_ids: string[];
  changed_conflict_ids: string[];
  new_requirement_ids: string[];
  modified_requirement_ids: string[];
  unchanged_requirement_ids: string[];
  summary: string;
}

export interface SpecVersionBundle {
  version: number;
  label: string;
  created_at: string;
  conflicts: ConflictItem[];
  workarounds: WorkaroundProposal[];
  architecture_spec: CompliantArchitectureSpec;
  policy_requirements: PolicyRequirement[];
  diff_from_previous: SpecDiff | null;
}

export interface RiskComponent {
  factor: string;
  points: number;
  max_points: number;
  explanation: string;
}

export interface RiskBreakdown {
  overall_score: number;
  risk_level: Severity;
  components: RiskComponent[];
  formula_summary: string;
}

export interface AgentTraceEvent {
  step: number;
  agent_name: string;
  status: "started" | "completed" | "degraded" | "failed" | "skipped";
  duration_ms: number;
  message: string;
  timestamp: string;
}

export interface NormalizedClause {
  clause_id: string;
  section_id: string;
  jurisdiction: string;
  instrument: string;
  section_number: string;
  modality: "MUST" | "MUST_NOT" | "MAY";
  action: string;
  obj: string;
  condition: string;
  time_bound: {
    raw_phrase: string;
    value: number;
    unit: string;
    hours_equivalent: number | null;
    age_years: number | null;
  } | null;
  char_start: number;
  char_end: number;
  verbatim_quote: string;
  source_url: string;
  topic_tags: string[];
  applies_to_feature: boolean;
}

export interface AnalysisReport {
  report_id: string;
  run_id: string;
  created_at: string;
  disclaimer: string;
  corpus_source: string;
  attributions: CorpusAttribution[];
  provider_used: "mock" | "gemini";
  cache_hit: boolean;
  feature_profile: FeatureProfile;
  jurisdictions: string[];
  sector: Sector;
  retrieval_log: RetrievalLogEntry[];
  normalized_clauses: NormalizedClause[];
  matrix: ObligationMatrixEntry[];
  clause_matrix: ClauseMatrixCell[];
  conflicts: ConflictItem[];
  workarounds: WorkaroundProposal[];
  architecture_spec: CompliantArchitectureSpec;
  policy_requirements: PolicyRequirement[];
  spec_versions: SpecVersionBundle[];
  latest_diff: SpecDiff | null;
  citation_audit: CitationAuditEntry[];
  rights_guard_audit: RightsGuardEntry[];
  ungrounded_dropped_count: number;
  empty_jurisdictions_notices: Record<string, string>;
  risk_breakdown: RiskBreakdown;
  agent_trace: AgentTraceEvent[];
  markdown_export: string;
}
