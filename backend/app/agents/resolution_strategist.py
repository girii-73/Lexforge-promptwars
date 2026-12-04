"""Agent 6: Resolution Strategist — proposes corpus-backed workarounds and versioned specs."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.agents.base import AgentContext
from app.knowledge.citation_verifier import extract_verbatim_span, find_keyword_span
from app.knowledge.rights_guard import RightsGuard
from app.models.analysis import (
    ArchitectureComponent,
    CitationSpanRef,
    CompliantArchitectureSpec,
    ConflictItem,
    DataFlowEdge,
    FeatureProfile,
    PolicyRequirement,
    Severity,
    WorkaroundProposal,
)
from app.models.jurisdiction import Sector
from app.models.regulation import NormalizedClause

ROLE_PROMPT = (
    "Draft legally defensible technical workarounds, a Compliant Architecture Spec, and "
    "numbered Policy Requirements (REQ-001...) grounded strictly in retrieved corpus provisions. "
    "Never invent citations or weaken mandatory statutory rights."
)


class ResolutionStrategistInput(BaseModel):
    """Input schema for ResolutionStrategistAgent."""

    feature_profile: FeatureProfile
    conflicts: list[ConflictItem]
    clauses: list[NormalizedClause]
    jurisdictions: list[str]
    sector: Sector


class ResolutionPlanOutput(BaseModel):
    """Ranked workarounds, Compliant Architecture Spec v1, and Policy Specification."""

    workarounds: list[WorkaroundProposal] = Field(default_factory=list)
    architecture_spec: CompliantArchitectureSpec
    policy_requirements: list[PolicyRequirement] = Field(default_factory=list)


def _find_supporting_citations(
    tags: set[str],
    clauses: list[NormalizedClause],
    ctx: AgentContext,
) -> list[CitationSpanRef]:
    refs: list[CitationSpanRef] = []
    seen: set[str] = set()
    for cl in clauses:
        if not (set(cl.topic_tags) & tags):
            continue
        if cl.section_id in seen:
            continue
        sec = ctx.corpus.get_section(cl.section_id)
        if sec is None:
            continue
        seen.add(cl.section_id)
        refs.append(extract_verbatim_span(sec, cl.char_start, cl.char_end))
        if len(refs) >= 3:
            break
    return refs


def _build_mermaid_architecture(zones: list[str], has_ai: bool, has_transfers: bool) -> str:
    lines = ["flowchart LR", '    User["End User / Client"] --> Edge["Regional Edge Router"]']
    for z in zones:
        safe = f"Pod_{z}"
        lines.append(f'    Edge --> {safe}["{z} Residency Pod (Encrypted Store + Audit Vault)"]')
        if has_transfers:
            lines.append(
                f'    {safe} -->|"Aggregated / PII-Redacted Telemetry Only"| Analytics["Central Analytics"]'
            )
        lines.append(
            f'    {safe} -->|"Strict SLA Export"| IncidentBus["Unified Incident Alert Bus"]'
        )
    if has_ai:
        lines.append(
            '    Edge -->|"Consent & Transparency Gate"| AIGate["Policy-Gated AI Inference"]'
        )
    return "\n".join(lines)


class ResolutionStrategistAgent:
    """Drafts corpus-grounded technical workarounds, architecture specs, and REQ-001+ policies."""

    name = "ResolutionStrategist"
    role_prompt = ROLE_PROMPT

    async def run(
        self,
        payload: ResolutionStrategistInput,
        ctx: AgentContext,
    ) -> ResolutionPlanOutput:
        """Synthesize ranked workarounds, Compliant Architecture Spec v1, and Policy Requirements."""
        workarounds: list[WorkaroundProposal] = []
        by_rule: dict[str, list[ConflictItem]] = {}
        for conf in payload.conflicts:
            by_rule.setdefault(conf.ontology_rule_id, []).append(conf)

        rights_guard = RightsGuard()
        registry = rights_guard.build_registry(payload.clauses)
        strict_breach_hours, _ = rights_guard.strictest_breach_window_hours(registry)
        breach_label = (
            f"<= {int(strict_breach_hours) if strict_breach_hours.is_integer() else strict_breach_hours} hours"
            if strict_breach_hours is not None
            else "strictest statutory SLA"
        )

        # 1. Regional Data Residency + Audit Vault (addresses localization vs transfer/audit)
        loc_confs = by_rule.get("ONT-LOCALIZATION-VS-TRANSFER", []) + by_rule.get(
            "ONT-LOCALIZATION-VS-AUDIT", []
        )
        if loc_confs:
            cites = _find_supporting_citations(
                {"localization", "cross_border_transfer", "regulator_audit"},
                payload.clauses,
                ctx,
            )
            if cites:
                workarounds.append(
                    WorkaroundProposal(
                        id="WK-REGIONAL-RESIDENCY-VAULT",
                        rank=1,
                        status="supported",
                        strategy_kind="regional_data_architecture",
                        title="Regional Data Residency Pods + Local Regulator Audit Vault",
                        summary=(
                            "Keep raw payment, personal, and ICT log records inside regional residency pods "
                            "while exporting only irreversibly anonymized/aggregated metrics externally and "
                            "exposing scoped supervisory audit portals per region."
                        ),
                        addresses_conflict_ids=[c.id for c in loc_confs],
                        citations=cites,
                        implementation_steps=[
                            "Pin raw storage buckets and databases strictly within each selected jurisdiction zone.",
                            "Strip identifiers and irreversibly aggregate analytics before cross-border transmission.",
                            "Provide authenticated in-region regulator inspection/audit exports without global raw replication.",
                        ],
                        trade_offs=[
                            "Increases multi-region cloud infrastructure overhead.",
                            "External analytics pipelines receive aggregate metrics instead of raw user records.",
                        ],
                        residual_risk=Severity.LOW,
                        engineering_effort="high",
                        effectiveness_score=94,
                        dependency_section_ids=sorted(
                            {c.section_id for c in cites}
                            | {sid for conf in loc_confs for sid in conf.dependency_section_ids}
                        ),
                    )
                )
            else:
                workarounds.append(
                    WorkaroundProposal(
                        id="WK-IRREDUCIBLE-LOCALIZATION",
                        rank=1,
                        status="irreducible_conflict",
                        strategy_kind="irreducible_conflict",
                        title="irreducible conflict - requires qualified legal counsel",
                        summary="No retrieved corpus provision supports a technical cross-border workaround.",
                        addresses_conflict_ids=[c.id for c in loc_confs],
                        citations=[],
                        implementation_steps=[],
                        trade_offs=["Requires qualified legal counsel sign-off."],
                        residual_risk=Severity.CRITICAL,
                        engineering_effort="high",
                        effectiveness_score=0,
                        dependency_section_ids=sorted(
                            {sid for conf in loc_confs for sid in conf.dependency_section_ids}
                        ),
                    )
                )

        # 2. Retention Partitioning + Immutable Erasure Pipeline
        ret_confs = by_rule.get("ONT-RETENTION-VS-ERASURE", [])
        if ret_confs:
            cites = _find_supporting_citations({"retention", "erasure"}, payload.clauses, ctx)
            if cites:
                workarounds.append(
                    WorkaroundProposal(
                        id="WK-SEGREGATED-RETENTION-ERASURE",
                        rank=2,
                        status="supported",
                        strategy_kind="strictest_common_denominator",
                        title="Segregate Statutory AML/Audit Ledgers from Erasable User Transcripts",
                        summary=(
                            "Separate records covered by mandatory statutory recordkeeping into an access-restricted "
                            "compliance archive while enforcing immediate automated erasure across conversational "
                            "transcripts, behavioral profiles, and optional telemetry."
                        ),
                        addresses_conflict_ids=[c.id for c in ret_confs],
                        citations=cites,
                        implementation_steps=[
                            "Split database schemas into statutory compliance ledgers vs. erasable interaction stores.",
                            "Execute user erasure requests immediately on non-statutory stores without blocking or delaying erasure.",
                            "Purge statutory ledgers automatically upon expiry of the mandated retention window.",
                        ],
                        trade_offs=[
                            "Requires strict schema separation and automated erasure orchestration.",
                        ],
                        residual_risk=Severity.LOW,
                        engineering_effort="medium",
                        effectiveness_score=91,
                        dependency_section_ids=sorted(
                            {c.section_id for c in cites}
                            | {sid for conf in ret_confs for sid in conf.dependency_section_ids}
                        ),
                    )
                )

        # 3. Strictest Common Denominator Breach Notification SLA
        breach_confs = by_rule.get("ONT-BREACH-WINDOW-DIVERGENCE", [])
        if breach_confs:
            cites = _find_supporting_citations({"breach_notification"}, payload.clauses, ctx)
            if cites:
                workarounds.append(
                    WorkaroundProposal(
                        id="WK-STRICT-BREACH-SLA",
                        rank=3,
                        status="supported",
                        strategy_kind="strictest_common_denominator",
                        title=f"Unified Incident Alerting Pipeline ({breach_label} Strictest SLA)",
                        summary=(
                            f"Bind global incident triage and automated authority-reporting runbooks to the "
                            f"strictest statutory notification deadline ({breach_label}) so every jurisdiction's "
                            f"mandatory reporting clock is met without delay."
                        ),
                        addresses_conflict_ids=[c.id for c in breach_confs],
                        citations=cites,
                        implementation_steps=[
                            f"Configure SIEM paging and automated incident templates to trigger within {breach_label}.",
                            "Maintain local immutable ICT logs inside regional pods for statutory inspection.",
                        ],
                        trade_offs=[
                            "Requires 24/7 automated SOC escalation across all regions.",
                        ],
                        residual_risk=Severity.LOW,
                        engineering_effort="medium",
                        effectiveness_score=93,
                        dependency_section_ids=sorted(
                            {c.section_id for c in cites}
                            | {sid for conf in breach_confs for sid in conf.dependency_section_ids}
                        ),
                    )
                )

        # 4. Stricter Consent & AI Safeguard Gates (never bypasses mandatory rights)
        consent_ai_confs = by_rule.get("ONT-AGE-THRESHOLD-DIVERGENCE", []) + by_rule.get(
            "ONT-AI-EMOTION-VS-PERMISSIVE", []
        )
        if consent_ai_confs:
            cites = _find_supporting_citations(
                {"children_consent", "ai_emotion_restriction", "consent_disclosure"},
                payload.clauses,
                ctx,
            )
            if cites:
                workarounds.append(
                    WorkaroundProposal(
                        id="WK-STRICT-CONSENT-AND-AI-GATE",
                        rank=4,
                        status="supported",
                        strategy_kind="consent_flow_variants",
                        title="Age-Verified Parental Consent + Transparent AI Opt-In Controls",
                        summary=(
                            "Enforce verified guardian authorization below the highest applicable statutory age "
                            "threshold, suppress prohibited workplace/education emotion inference, and provide clear "
                            "AI transparency disclosures."
                        ),
                        addresses_conflict_ids=[c.id for c in consent_ai_confs],
                        citations=cites,
                        implementation_steps=[
                            "Collect neutral age verification and require parental/guardian authorization for minors.",
                            "Restrict emotion-inference pipelines where prohibited and present clear AI disclosure notices.",
                        ],
                        trade_offs=[
                            "Adds onboarding verification steps for minor cohorts.",
                        ],
                        residual_risk=Severity.LOW,
                        engineering_effort="medium",
                        effectiveness_score=89,
                        dependency_section_ids=sorted(
                            {c.section_id for c in cites}
                            | {
                                sid
                                for conf in consent_ai_confs
                                for sid in conf.dependency_section_ids
                            }
                        ),
                    )
                )

        # Handle any remaining conflict lacking a workaround -> irreducible conflict marker
        covered_conflict_ids = {cid for wk in workarounds for cid in wk.addresses_conflict_ids}
        uncovered = [c for c in payload.conflicts if c.id not in covered_conflict_ids]
        if uncovered:
            workarounds.append(
                WorkaroundProposal(
                    id="WK-IRREDUCIBLE-RESIDUAL",
                    rank=len(workarounds) + 1,
                    status="irreducible_conflict",
                    strategy_kind="irreducible_conflict",
                    title="irreducible conflict - requires qualified legal counsel",
                    summary="No retrieved corpus provision directly resolves the remaining statutory tension.",
                    addresses_conflict_ids=[c.id for c in uncovered],
                    citations=[],
                    implementation_steps=[],
                    trade_offs=["Escalate to qualified regional legal counsel before deployment."],
                    residual_risk=Severity.HIGH,
                    engineering_effort="high",
                    effectiveness_score=0,
                    dependency_section_ids=sorted(
                        {sid for c in uncovered for sid in c.dependency_section_ids}
                    ),
                )
            )

        workarounds.sort(key=lambda w: (-w.effectiveness_score, w.id))
        ranked_workarounds = [
            wk.model_copy(update={"rank": idx + 1}) for idx, wk in enumerate(workarounds)
        ]

        # Build Compliant Architecture Spec v1
        zones = sorted({j.upper() for j in payload.jurisdictions})
        components = [
            ArchitectureComponent(
                id="comp-edge",
                name="Regional Edge & Policy Gateway",
                zone="GLOBAL_EDGE",
                purpose="Routes traffic by residency zone and enforces age/AI consent gates.",
                controls=["Zero-trust auth", "Consent verification", "AI transparency banner"],
            ),
            *[
                ArchitectureComponent(
                    id=f"comp-pod-{z.lower()}",
                    name=f"{z} Residency & Compliance Pod",
                    zone=z,
                    purpose=f"Stores regional personal/payment records, erasure queues, and local audit vaults in {z}.",
                    controls=[
                        "In-region encryption keys",
                        "Segregated AML vs. erasable tables",
                        "Regulator audit export endpoint",
                    ],
                )
                for z in zones
            ],
            ArchitectureComponent(
                id="comp-soc",
                name="Unified Incident Response & Notification Bus",
                zone="SECURITY_OPS",
                purpose=f"Dispatches verified breach alerts within {breach_label}.",
                controls=["Automated SIEM correlation", f"Strict {breach_label} reporting SLA"],
            ),
        ]
        flows = [
            DataFlowEdge(
                source="End User",
                target="Regional Edge & Policy Gateway",
                data_class="Interaction & Consent Events",
                safeguard="TLS 1.3 + Age/AI consent check",
            ),
            *[
                DataFlowEdge(
                    source="Regional Edge & Policy Gateway",
                    target=f"{z} Residency & Compliance Pod",
                    data_class="Regional Personal & Transaction Records",
                    safeguard="Strict regional pinning + segregated retention TTL",
                )
                for z in zones
            ],
        ]
        if payload.feature_profile.cross_border_transfers:
            flows.append(
                DataFlowEdge(
                    source="Regional Residency Pods",
                    target="Central Analytics",
                    data_class="Irreversibly Aggregated Telemetry",
                    safeguard="Local PII redaction & k-anonymized aggregation prior to egress",
                )
            )

        arch_spec = CompliantArchitectureSpec(
            version=1,
            residency_zones=zones,
            components=components,
            data_flows=flows,
            mermaid_diagram=_build_mermaid_architecture(
                zones,
                payload.feature_profile.ai_use,
                payload.feature_profile.cross_border_transfers,
            ),
        )

        # Build numbered Policy Requirements (REQ-001...) grounded in corpus sections
        requirements: list[PolicyRequirement] = []
        seen_req_sections: set[str] = set()
        req_counter = 1

        # First emit requirements bound to each conflict's cited corpus sections
        for conf in payload.conflicts:
            linked_wks = [w.id for w in ranked_workarounds if conf.id in w.addresses_conflict_ids]
            primary_cite = conf.citations[0]
            if primary_cite.section_id in seen_req_sections:
                continue
            seen_req_sections.add(primary_cite.section_id)
            req_id = f"REQ-{req_counter:03d}"
            req_counter += 1
            time_limit = (
                strict_breach_hours
                if conf.ontology_rule_id == "ONT-BREACH-WINDOW-DIVERGENCE"
                else None
            )
            requirements.append(
                PolicyRequirement(
                    req_id=req_id,
                    title=f"Enforce Controls for {conf.title}",
                    requirement_text=(
                        f"Implement technical controls resolving {conf.id} while preserving all "
                        f"mandatory statutory rights cited in {primary_cite.section_id}."
                        + (
                            f" Breach notification SLA must not exceed {breach_label}."
                            if time_limit is not None
                            else ""
                        )
                    ),
                    citations=conf.citations,
                    linked_conflict_ids=[conf.id],
                    linked_workaround_ids=linked_wks,
                    strictest_time_bound_hours=time_limit,
                    dependency_section_ids=conf.dependency_section_ids,
                    version_created=1,
                )
            )

        # Ensure at least one corpus-grounded requirement per mandatory retrieved clause if no conflicts fired
        if not requirements:
            for cl in payload.clauses[:5]:
                if cl.section_id in seen_req_sections:
                    continue
                sec = ctx.corpus.get_section(cl.section_id)
                if sec is None:
                    continue
                seen_req_sections.add(cl.section_id)
                span_start, span_end = find_keyword_span(sec, cl.topic_tags)
                cite = extract_verbatim_span(sec, span_start, span_end)
                requirements.append(
                    PolicyRequirement(
                        req_id=f"REQ-{req_counter:03d}",
                        title=f"Mandatory Control for {sec.instrument} {sec.section_number}",
                        requirement_text=(
                            f"Satisfy statutory obligation ({cl.modality} {cl.action}) from {sec.section_id}."
                        ),
                        citations=[cite],
                        linked_conflict_ids=[],
                        linked_workaround_ids=[],
                        strictest_time_bound_hours=(
                            cl.time_bound.hours_equivalent if cl.time_bound else None
                        ),
                        dependency_section_ids=[sec.section_id],
                        version_created=1,
                    )
                )
                req_counter += 1

        return ResolutionPlanOutput(
            workarounds=ranked_workarounds,
            architecture_spec=arch_spec,
            policy_requirements=requirements,
        )
