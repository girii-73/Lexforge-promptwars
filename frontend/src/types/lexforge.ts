export type Sector = "fintech" | "health" | "edtech" | "ai" | "telecom" | "general";

export type ConflictType = "direct_contradiction" | "stricter_overlap" | "ambiguity_gap";

export type Severity = "critical" | "high" | "medium" | "low";

export type ObligationStatus =
  | "prohibited_or_high_risk"
  | "restricted"
  | "conditional"
  | "compliant_with_controls"
  | "not_triggered";

export type StrategyType =
  | "geo_fencing"
  | "strictest_common_denominator"
  | "regional_data_architecture"
  | "consent_flow_variants"
  | "feature_flags"
  | "contractual_mechanisms";

export interface JurisdictionConfig {
  code: string;
  name: string;
  region: string;
  regulator: string;
  data_file: string;
  default_enabled: boolean;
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

export interface ConfigResponse {
  jurisdictions: JurisdictionConfig[];
  sectors: SectorOption[];
  presets: PresetScenario[];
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
  extraction_confidence: number;
}

export interface ObligationMatrixEntry {
  jurisdiction: string;
  jurisdiction_name: string;
  provision_id: string;
  instrument: string;
  article_section: string;
  topic: string;
  obligation_summary: string;
  status: ObligationStatus;
  applicability_rationale: string;
  source_url: string;
  verified: boolean;
  needs_human_legal_review: boolean;
}

export interface CitationRef {
  provision_id: string;
  jurisdiction: string;
  instrument: string;
  article_section: string;
  source_url: string;
  verified: boolean;
}

export interface ConflictItem {
  id: string;
  title: string;
  conflict_type: ConflictType;
  severity: Severity;
  jurisdictions: string[];
  citations: CitationRef[];
  summary: string;
  mechanism: string;
  rule_id: string | null;
  confidence: number;
  verified: boolean;
  needs_human_legal_review: boolean;
  review_reason: string | null;
}

export interface ResolutionStrategy {
  id: string;
  rank: number;
  strategy_type: StrategyType;
  title: string;
  summary: string;
  addresses_conflict_ids: string[];
  implementation_steps: string[];
  trade_offs: string[];
  residual_risk: Severity;
  engineering_effort: "low" | "medium" | "high";
  effectiveness_score: number;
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

export interface AnalysisReport {
  report_id: string;
  created_at: string;
  disclaimer: string;
  provider_used: "mock" | "gemini";
  cache_hit: boolean;
  feature_profile: FeatureProfile;
  jurisdictions: string[];
  sector: Sector;
  matrix: ObligationMatrixEntry[];
  conflicts: ConflictItem[];
  resolutions: ResolutionStrategy[];
  risk_breakdown: RiskBreakdown;
  agent_trace: AgentTraceEvent[];
  unverified_count: number;
  human_review_required: boolean;
  markdown_export: string;
}
