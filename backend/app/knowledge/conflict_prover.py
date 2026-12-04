"""Corpus-agnostic clause normalization, ontology conflict matrix, and formal conflict proofs."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from app.knowledge.citation_verifier import extract_verbatim_span, find_keyword_span
from app.knowledge.corpus_adapter import KnowledgeCorpus
from app.knowledge.retrieval import TaxonomyDefinition
from app.models.analysis import (
    ClauseMatrixCell,
    ConflictItem,
    ConflictProof,
    ConflictType,
    FeatureProfile,
    ProofPremise,
    Severity,
)
from app.models.jurisdiction import Sector
from app.models.regulation import CorpusSection, NormalizedClause, TimeBound

_RETENTION_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(year|years|yr|yrs|month|months|mo|day|days|hour|hours)\b",
    re.IGNORECASE,
)
_AGE_PLUS_RE = re.compile(
    r"(?:aged?|ages?|users?|minors?|children|students?)\s*(?:of\s*)?(\d{1,2})\s*\+",
    re.IGNORECASE,
)
_UNDER_AGE_RE = re.compile(r"(?:under|below|<)\s*(?:age\s*)?(\d{1,2})\b", re.IGNORECASE)
_NUM_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "ten": 10,
    "fifteen": 15,
    "thirty": 30,
    "sixty": 60,
}
_TIME_BOUND_RE = re.compile(
    r"\b(\d+|one|two|three|four|five|six|seven|eight|ten|fifteen|thirty|sixty)\s+"
    r"(hours?|calendar\s+days?|days?|months?|years?)\b",
    re.IGNORECASE,
)
_AGE_STATUTE_RE = re.compile(
    r"\b(?:under\s+(?:the\s+)?age(?:\s+of)?|at\s+least|under)\s+(\d{1,2})(?:\s+years)?\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class OntologyRule:
    """Mutually exclusive action pair defined in ontology.json."""

    rule_id: str
    action_a: str
    action_b: str
    conflict_type: ConflictType
    severity: Severity
    title: str
    feature_trigger: str
    explanation: str
    require_distinct_time_bounds: bool = False


def load_ontology(path: Path) -> list[OntologyRule]:
    """Load ontology exclusive-action rules from backend/data/ontology.json."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    rules: list[OntologyRule] = []
    for item in raw.get("exclusive_pairs", []):
        rules.append(
            OntologyRule(
                rule_id=str(item["id"]),
                action_a=str(item["action_a"]),
                action_b=str(item["action_b"]),
                conflict_type=ConflictType(item["conflict_type"]),
                severity=Severity(item["severity"]),
                title=str(item["title"]),
                feature_trigger=str(item["feature_trigger"]),
                explanation=str(item["explanation"]),
                require_distinct_time_bounds=bool(item.get("require_distinct_time_bounds", False)),
            )
        )
    return rules


def _contains_any(text: str, terms: tuple[str, ...]) -> bool:
    return any(term in text for term in terms)


def extract_feature_profile_deterministic(
    feature_description: str,
    sector: Sector,
) -> FeatureProfile:
    """Extract purely technical product facts from feature prose (zero law facts)."""
    lower = feature_description.lower()

    data_categories: list[str] = []
    if _contains_any(lower, ("voice", "audio", "call", "speech", "recording")):
        data_categories.append("voice_audio_biometrics")
    if _contains_any(lower, ("emotion", "sentiment", "mood", "facial", "affect")):
        data_categories.append("emotion_affect_inference")
    if _contains_any(lower, ("transcript", "chat", "message", "log")):
        data_categories.append("conversation_transcripts")
    if _contains_any(lower, ("kyc", "payment", "transaction", "bank", "financial")):
        data_categories.append("financial_payment_records")
    if _contains_any(lower, ("health", "medical", "wellness", "patient")):
        data_categories.append("health_records")
    if _contains_any(lower, ("student", "education", "school", "classroom")):
        data_categories.append("education_records")
    if not data_categories:
        data_categories.append("general_personal_data")

    ai_capabilities: list[str] = []
    if _contains_any(lower, ("ai", "ml", "model", "llm", "assistant", "automated")):
        ai_capabilities.append("automated_ai_processing")
    if _contains_any(lower, ("emotion", "sentiment", "affect")):
        ai_capabilities.append("emotion_recognition")
    if _contains_any(lower, ("voice", "speech", "transcript")):
        ai_capabilities.append("speech_transcription")
    ai_use = bool(ai_capabilities) or sector == Sector.AI

    min_age: int | None = None
    m_plus = _AGE_PLUS_RE.search(lower)
    m_under = _UNDER_AGE_RE.search(lower)
    if m_plus:
        min_age = int(m_plus.group(1))
    elif m_under:
        min_age = max(0, int(m_under.group(1)) - 1)
    elif _contains_any(lower, ("child", "children", "minor", "teen", "student")):
        min_age = 13

    user_groups = ["general_consumers"]
    if min_age is not None and min_age < 18:
        user_groups.append(f"minors_aged_{min_age}_plus")
    if _contains_any(lower, ("employee", "staff", "workplace")):
        user_groups.append("workplace_staff")
    if _contains_any(lower, ("student", "school", "university")):
        user_groups.append("students")

    cross_border = _contains_any(
        lower,
        (
            "overseas",
            "cross-border",
            "cross border",
            "us vendor",
            "us analytics",
            "third-party",
            "foreign",
            "abroad",
            "global",
            "transfers",
            "shares data",
        ),
    )
    transfer_destinations = ["US_OR_OVERSEAS_VENDOR"] if cross_border else []

    ret_days: int | None = None
    ret_label = "Not specified"
    m_ret = _RETENTION_RE.search(lower)
    if m_ret:
        amt = float(m_ret.group(1))
        unit = m_ret.group(2).lower()
        if unit.startswith("year") or unit.startswith("yr"):
            ret_days = round(amt * 365)
            ret_label = f"{m_ret.group(1)} years ({ret_days} days)"
        elif unit.startswith("month") or unit == "mo":
            ret_days = round(amt * 30)
            ret_label = f"{m_ret.group(1)} months ({ret_days} days)"
        elif unit.startswith("day"):
            ret_days = round(amt)
            ret_label = f"{ret_days} days"
        else:
            ret_days = max(1, round(amt / 24.0))
            ret_label = f"{m_ret.group(1)} hours"

    purposes: list[str] = []
    if _contains_any(lower, ("support", "customer", "assistant")):
        purposes.append("customer_support")
    if _contains_any(lower, ("analytics", "vendor", "telemetry")):
        purposes.append("third_party_analytics")
    if _contains_any(lower, ("payment", "transaction", "aml", "kyc", "audit")):
        purposes.append("payment_and_compliance_records")
    if not purposes:
        purposes.append("core_service_delivery")

    data_flows = ["end_user -> ingestion_api", "ingestion_api -> persistent_store"]
    if ai_use:
        data_flows.append("persistent_store -> ai_inference")
    if cross_border:
        data_flows.append("persistent_store -> overseas_analytics_vendor")

    security_signals = ["persistent_personal_data_store", "incident_notification_surface"]
    if _contains_any(lower, ("72-hour", "72 hour", "breach", "incident", "sla")):
        security_signals.append("incident_response_sla_configured")
    if _contains_any(lower, ("audit", "regulator", "examination")):
        security_signals.append("regulator_audit_surface")

    feature_facts: list[str] = [
        f"Sector context: {sector.value}",
        f"Data categories: {', '.join(data_categories)}",
    ]
    if ret_days is not None:
        feature_facts.append(f"Feature retains records for {ret_label}.")
    if cross_border:
        feature_facts.append(
            "Feature transfers personal/transaction records across borders to an overseas vendor."
        )
    if min_age is not None and min_age < 18:
        feature_facts.append(f"Feature onboards users aged {min_age}+ (includes minors).")
    if ai_use:
        feature_facts.append(
            f"Feature uses AI capabilities: {', '.join(ai_capabilities) or 'general AI'}."
        )
    if security_signals:
        feature_facts.append("Feature stores personal data subject to security incident reporting.")

    summary = feature_description.strip()
    if len(summary) > 280:
        summary = summary[:277].rstrip() + "..."

    return FeatureProfile(
        summary=summary,
        data_categories=data_categories,
        data_flows=data_flows,
        purposes=purposes,
        user_groups=user_groups,
        minimum_user_age=min_age,
        cross_border_transfers=cross_border,
        transfer_destinations=transfer_destinations,
        ai_use=ai_use,
        ai_capabilities=ai_capabilities,
        retention_period_days=ret_days,
        retention_label=ret_label,
        security_signals=security_signals,
        feature_facts=feature_facts,
        extraction_confidence=0.90,
    )


def derive_query_tags(profile: FeatureProfile, sector: Sector) -> set[str]:
    """Derive generic obligation tags from technical FeatureProfile signals."""
    tags: set[str] = {"breach_notification", "regulator_audit"}
    if profile.retention_period_days or "conversation_transcripts" in profile.data_categories:
        tags.update({"erasure", "retention"})
    if profile.cross_border_transfers:
        tags.update({"cross_border_transfer", "localization", "consent_disclosure"})
    if profile.minimum_user_age is not None and profile.minimum_user_age < 18:
        tags.update({"children_consent", "consent_disclosure"})
    if profile.ai_use or "emotion_affect_inference" in profile.data_categories:
        tags.update({"ai_emotion_restriction", "consent_disclosure"})
    if sector == Sector.FINTECH or "financial_payment_records" in profile.data_categories:
        tags.update({"retention", "localization", "regulator_audit", "erasure"})
    return tags


def parse_time_bound(text: str, *, prefer_age: bool = False) -> TimeBound | None:
    """Parse numeric hours/days/months/years or age thresholds from verbatim corpus text."""
    if prefer_age:
        m_age = _AGE_STATUTE_RE.search(text)
        if m_age:
            age_val = int(m_age.group(1))
            if 5 <= age_val <= 25:
                return TimeBound(
                    raw_phrase=m_age.group(0),
                    value=float(age_val),
                    unit="years_age",
                    age_years=age_val,
                )

    for match in _TIME_BOUND_RE.finditer(text):
        raw_num = match.group(1).lower()
        val = float(_NUM_WORDS.get(raw_num, raw_num)) if raw_num in _NUM_WORDS else float(raw_num)
        unit = match.group(2).lower()
        if "hour" in unit:
            hours = val
        elif "day" in unit:
            hours = val * 24.0
        elif "month" in unit:
            hours = val * 24.0 * 30.0
        else:
            hours = val * 24.0 * 365.0
        return TimeBound(
            raw_phrase=match.group(0),
            value=val,
            unit=unit,
            hours_equivalent=round(hours, 2),
        )
    return None


def _detect_modality(
    text: str, default_modality: Literal["MUST", "MUST_NOT", "MAY"]
) -> Literal["MUST", "MUST_NOT", "MAY"]:
    lower = text.lower()
    if any(p in lower for p in ("shall be prohibited", "shall not", "must not", "prohibited")):
        return "MUST_NOT"
    if any(p in lower for p in ("shall ", "must ", "mandatorily", "required to")):
        return "MUST"
    if any(p in lower for p in ("may ", "should ")):
        return "MAY"
    return default_modality


def _trigger_matches(trigger: str, profile: FeatureProfile, sector: Sector) -> bool:
    if trigger == "long_retention_or_financial_records":
        return (
            (profile.retention_period_days or 0) >= 180
            or sector == Sector.FINTECH
            or "financial_payment_records" in profile.data_categories
        )
    if trigger == "cross_border_transfers":
        return profile.cross_border_transfers
    if trigger == "multi_jurisdiction_storage":
        return True
    if trigger == "minors_present":
        return profile.minimum_user_age is not None and profile.minimum_user_age < 18
    if trigger == "ai_emotion_or_biometrics":
        return (
            profile.ai_use
            or "emotion_affect_inference" in profile.data_categories
            or "voice_audio_biometrics" in profile.data_categories
        )
    return True


def normalize_sections_to_clauses(
    sections: list[CorpusSection],
    taxonomy: TaxonomyDefinition,
    profile: FeatureProfile,
    sector: Sector,
) -> list[NormalizedClause]:
    """Normalize retrieved corpus sections into deontic clauses with verbatim quotes."""
    clauses: list[NormalizedClause] = []
    for sec in sections:
        tags = taxonomy.tag_text(sec.verbatim_text)
        if not tags:
            tags = ["consent_disclosure"]
        for tag in tags:
            meta = taxonomy.obligations.get(tag)
            keywords = list(meta["keywords"]) if meta is not None else []
            action = meta["action"] if meta is not None else tag
            default_mod = meta["default_modality"] if meta is not None else "MUST"
            mod_literal: Literal["MUST", "MUST_NOT", "MAY"] = (
                "MUST_NOT"
                if default_mod == "MUST_NOT"
                else "MAY"
                if default_mod == "MAY"
                else "MUST"
            )
            span_start, span_end = find_keyword_span(sec, keywords)
            span_ref = extract_verbatim_span(sec, span_start, span_end)
            modality = _detect_modality(span_ref.verbatim_quote, mod_literal)
            time_bound = parse_time_bound(
                span_ref.verbatim_quote,
                prefer_age=(tag == "children_consent"),
            ) or parse_time_bound(sec.verbatim_text, prefer_age=(tag == "children_consent"))

            clauses.append(
                NormalizedClause(
                    clause_id=f"CL-{sec.section_id}-{tag.upper()}",
                    section_id=sec.section_id,
                    jurisdiction=sec.jurisdiction,
                    instrument=sec.instrument,
                    section_number=sec.section_number,
                    modality=modality,
                    action=action,
                    obj=tag,
                    condition=f"Applies when feature involves {tag.replace('_', ' ')}",
                    time_bound=time_bound,
                    char_start=span_ref.char_start,
                    char_end=span_ref.char_end,
                    verbatim_quote=span_ref.verbatim_quote,
                    source_url=sec.source_url,
                    topic_tags=[tag],
                    applies_to_feature=_clause_applies_to_feature(tag, profile, sector),
                )
            )
    return clauses


def _clause_applies_to_feature(tag: str, profile: FeatureProfile, sector: Sector) -> bool:
    if tag == "children_consent":
        return profile.minimum_user_age is not None and profile.minimum_user_age < 18
    if tag in {"cross_border_transfer", "localization"}:
        return profile.cross_border_transfers or sector == Sector.FINTECH
    if tag == "ai_emotion_restriction":
        return profile.ai_use or "emotion_affect_inference" in profile.data_categories
    if tag == "retention":
        return (
            (profile.retention_period_days or 0) >= 180
            or sector == Sector.FINTECH
            or "financial_payment_records" in profile.data_categories
        )
    return True


def _time_bounds_differ(a: NormalizedClause, b: NormalizedClause) -> bool:
    if a.time_bound is None or b.time_bound is None:
        return False
    if a.time_bound.age_years is not None and b.time_bound.age_years is not None:
        return a.time_bound.age_years != b.time_bound.age_years
    if a.time_bound.hours_equivalent is not None and b.time_bound.hours_equivalent is not None:
        return abs(a.time_bound.hours_equivalent - b.time_bound.hours_equivalent) >= 1.0
    return False


def prove_conflicts_from_clauses(
    *,
    clauses: list[NormalizedClause],
    ontology: list[OntologyRule],
    profile: FeatureProfile,
    sector: Sector,
    corpus: KnowledgeCorpus,
) -> tuple[list[ClauseMatrixCell], list[ConflictItem]]:
    """Evaluate clause pairs against ontology exclusive-action rules and construct formal proofs."""
    matrix_cells: list[ClauseMatrixCell] = []
    conflicts: list[ConflictItem] = []
    seen_rule_pairs: set[tuple[str, str, str]] = set()

    # Evaluate ordered cross-jurisdictional pairs (limit matrix size sensibly for UI clarity)
    active_clauses = [c for c in clauses if c.applies_to_feature]
    for i, ca in enumerate(active_clauses):
        for cb in active_clauses[i + 1 :]:
            if ca.jurisdiction == cb.jurisdiction:
                continue

            matched_rule: OntologyRule | None = None
            for rule in ontology:
                if not _trigger_matches(rule.feature_trigger, profile, sector):
                    continue
                pair_match = (ca.action == rule.action_a and cb.action == rule.action_b) or (
                    ca.action == rule.action_b and cb.action == rule.action_a
                )
                if not pair_match:
                    continue
                if rule.require_distinct_time_bounds and not _time_bounds_differ(ca, cb):
                    continue
                matched_rule = rule
                break

            if matched_rule is None:
                if len(matrix_cells) < 30:
                    matrix_cells.append(
                        ClauseMatrixCell(
                            clause_a_id=ca.clause_id,
                            clause_b_id=cb.clause_id,
                            section_a_id=ca.section_id,
                            section_b_id=cb.section_id,
                            jurisdiction_a=ca.jurisdiction,
                            jurisdiction_b=cb.jurisdiction,
                            relation="compatible",
                            conflict_id=None,
                        )
                    )
                continue

            # Deduplicate by (rule_id, jurisdiction pair) for one canonical proof per cross-border clash.
            pair_key = (
                matched_rule.rule_id,
                min(ca.jurisdiction, cb.jurisdiction),
                max(ca.jurisdiction, cb.jurisdiction),
            )
            if pair_key in seen_rule_pairs:
                continue
            seen_rule_pairs.add(pair_key)

            sec_a = corpus.get_section(ca.section_id)
            sec_b = corpus.get_section(cb.section_id)
            if sec_a is None or sec_b is None:
                continue

            cite_a = extract_verbatim_span(sec_a, ca.char_start, ca.char_end)
            cite_b = extract_verbatim_span(sec_b, cb.char_start, cb.char_end)
            conflict_id = f"CONF-{matched_rule.rule_id}-{len(conflicts) + 1}"

            matrix_cells.append(
                ClauseMatrixCell(
                    clause_a_id=ca.clause_id,
                    clause_b_id=cb.clause_id,
                    section_a_id=ca.section_id,
                    section_b_id=cb.section_id,
                    jurisdiction_a=ca.jurisdiction,
                    jurisdiction_b=cb.jurisdiction,
                    relation="conflict",
                    conflict_id=conflict_id,
                )
            )

            feature_fact = (
                profile.feature_facts[0]
                if len(profile.feature_facts) == 1
                else " | ".join(profile.feature_facts[:3])
            )
            tb_a = f" (bound: {ca.time_bound.raw_phrase})" if ca.time_bound else ""
            tb_b = f" (bound: {cb.time_bound.raw_phrase})" if cb.time_bound else ""

            premises = [
                ProofPremise(
                    premise_number=1,
                    kind="verbatim_clause",
                    text=f"[{ca.jurisdiction}] {ca.instrument} {ca.section_number} ({ca.modality} {ca.action}{tb_a})",
                    section_id=ca.section_id,
                    verbatim_quote=cite_a.verbatim_quote,
                    source_url=cite_a.source_url,
                ),
                ProofPremise(
                    premise_number=2,
                    kind="verbatim_clause",
                    text=f"[{cb.jurisdiction}] {cb.instrument} {cb.section_number} ({cb.modality} {cb.action}{tb_b})",
                    section_id=cb.section_id,
                    verbatim_quote=cite_b.verbatim_quote,
                    source_url=cite_b.source_url,
                ),
                ProofPremise(
                    premise_number=3,
                    kind="feature_fact",
                    text=f"Proposed feature facts: {feature_fact}",
                ),
            ]
            derivation_steps = [
                f"Step 1: Clause {ca.clause_id} binds jurisdiction {ca.jurisdiction} to {ca.modality} '{ca.action}'{tb_a}.",
                f"Step 2: Clause {cb.clause_id} binds jurisdiction {cb.jurisdiction} to {cb.modality} '{cb.action}'{tb_b}.",
                f"Step 3: Feature facts trigger both obligations under ontology rule {matched_rule.rule_id}.",
                f"Step 4: {matched_rule.explanation}",
            ]
            conclusion = (
                f"Cannot be satisfied simultaneously because {ca.section_id} ({ca.jurisdiction}, {ca.action}{tb_a}) "
                f"and {cb.section_id} ({cb.jurisdiction}, {cb.action}{tb_b}) impose mutually exclusive or incompatible "
                f"requirements on the same data flow."
            )

            conflicts.append(
                ConflictItem(
                    id=conflict_id,
                    title=f"{matched_rule.title} ({ca.jurisdiction} vs. {cb.jurisdiction})",
                    conflict_type=matched_rule.conflict_type,
                    severity=matched_rule.severity,
                    jurisdictions=sorted({ca.jurisdiction, cb.jurisdiction}),
                    clause_a_id=ca.clause_id,
                    clause_b_id=cb.clause_id,
                    ontology_rule_id=matched_rule.rule_id,
                    citations=[cite_a, cite_b],
                    proof=ConflictProof(
                        premises=premises,
                        derivation_steps=derivation_steps,
                        conclusion=conclusion,
                    ),
                    confidence=0.95,
                    dependency_section_ids=sorted({ca.section_id, cb.section_id}),
                )
            )

    return matrix_cells, conflicts
