"""Deterministic feature extraction and cross-jurisdictional conflict rules engine."""

from __future__ import annotations

import re

from app.knowledge.loader import KnowledgeCorpus
from app.models.analysis import (
    CitationRef,
    ConflictItem,
    ConflictType,
    FeatureProfile,
    Severity,
)
from app.models.jurisdiction import Sector
from app.models.regulation import RegulationProvision

_RETENTION_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(year|years|yr|yrs|month|months|mo|day|days)\b",
    re.IGNORECASE,
)
_AGE_PLUS_RE = re.compile(
    r"(?:aged?|ages?|users?|minors?|children|students?)\s*(?:of\s*)?(\d{1,2})\s*\+",
    re.IGNORECASE,
)
_UNDER_AGE_RE = re.compile(
    r"(?:under|below|<)\s*(?:age\s*)?(\d{1,2})\b",
    re.IGNORECASE,
)


def _contains_any(text: str, terms: tuple[str, ...]) -> bool:
    return any(term in text for term in terms)


def _extract_retention(text: str) -> tuple[int | None, str]:
    match = _RETENTION_RE.search(text)
    if not match:
        return None, "Not specified"
    amount = float(match.group(1))
    unit = match.group(2).lower()
    if unit.startswith("year") or unit.startswith("yr"):
        days = round(amount * 365)
        label = f"{match.group(1)} years ({days} days)"
        return days, label
    if unit.startswith("month") or unit == "mo":
        days = round(amount * 30)
        label = f"{match.group(1)} months ({days} days)"
        return days, label
    days = round(amount)
    return days, f"{days} days"


def _extract_min_age(text: str) -> int | None:
    plus_match = _AGE_PLUS_RE.search(text)
    if plus_match:
        return int(plus_match.group(1))
    under_match = _UNDER_AGE_RE.search(text)
    if under_match:
        age = int(under_match.group(1))
        return max(0, age - 1)
    if _contains_any(text, ("child", "children", "minor", "minors", "teen", "student")):
        return 13
    return None


def extract_feature_profile_deterministic(
    feature_description: str,
    sector: Sector,
) -> FeatureProfile:
    """Deterministically extract structured privacy/compliance attributes from feature text."""
    lower = feature_description.lower()

    data_categories: list[str] = []
    if _contains_any(lower, ("voice", "audio", "call", "speech", "recording")):
        data_categories.append("voice_audio_biometrics")
    if _contains_any(lower, ("emotion", "sentiment", "mood", "facial", "affect")):
        data_categories.append("emotion_affect_inference")
    if _contains_any(lower, ("transcript", "chat", "message", "log")):
        data_categories.append("conversation_transcripts")
    if _contains_any(lower, ("kyc", "government id", "passport", "aadhaar", "pan", "payment")):
        data_categories.append("financial_identity_payment_data")
    if _contains_any(lower, ("health", "medical", "wellness", "patient", "diagnosis")):
        data_categories.append("health_wellness_data")
    if _contains_any(lower, ("student", "grade", "classroom", "school", "education")):
        data_categories.append("student_education_records")
    if not data_categories:
        data_categories.append("general_personal_data")

    ai_capabilities: list[str] = []
    if _contains_any(lower, ("ai", "ml", "model", "llm", "assistant", "chatbot", "automated")):
        ai_capabilities.append("conversational_or_automated_ai")
    if _contains_any(lower, ("emotion", "sentiment", "frustration", "affect")):
        ai_capabilities.append("emotion_recognition")
    if _contains_any(lower, ("voice", "speech", "transcript")):
        ai_capabilities.append("speech_transcription_and_audio_analysis")
    if _contains_any(lower, ("fraud", "scoring", "risk")):
        ai_capabilities.append("automated_risk_scoring")
    ai_use = bool(ai_capabilities) or sector == Sector.AI

    min_age = _extract_min_age(lower)
    user_groups = ["general_consumers"]
    if min_age is not None and min_age < 18:
        user_groups.append(f"minors_aged_{min_age}_plus")
    if _contains_any(lower, ("employee", "agent", "workplace", "staff")):
        user_groups.append("workplace_staff")
    if _contains_any(lower, ("student", "classroom", "university", "school")):
        user_groups.append("students")

    cross_border = _contains_any(
        lower,
        (
            "us analytics",
            "us vendor",
            "us cloud",
            "cross-border",
            "cross border",
            "overseas",
            "international",
            "shares data with",
            "analytics vendor",
            "analytics provider",
            "global",
        ),
    )
    transfer_destinations: list[str] = []
    if cross_border:
        if _contains_any(lower, ("us ", "u.s.", "united states", "us-based")):
            transfer_destinations.append("US")
        else:
            transfer_destinations.append("FOREIGN_VENDOR")

    retention_days, retention_label = _extract_retention(lower)

    purposes: list[str] = []
    if _contains_any(lower, ("support", "customer service", "assistant")):
        purposes.append("customer_support")
    if _contains_any(lower, ("analytics", "telemetry", "vendor")):
        purposes.append("third_party_analytics")
    if _contains_any(lower, ("emotion", "sentiment", "frustration")):
        purposes.append("emotion_and_engagement_profiling")
    if _contains_any(lower, ("kyc", "aml", "fraud", "payment")):
        purposes.append("aml_kyc_and_fraud_prevention")
    if _contains_any(lower, ("tutor", "learning", "education", "classroom")):
        purposes.append("educational_assistance")
    if not purposes:
        purposes.append("core_service_delivery")

    data_flows = ["end_user -> product_ingestion_api", "product_ingestion_api -> persistent_store"]
    if ai_use:
        data_flows.append("persistent_store -> ai_inference_pipeline")
    if cross_border:
        dest = ", ".join(transfer_destinations)
        data_flows.append(f"persistent_store -> cross_border_vendor ({dest})")

    security_signals = ["personal_data_at_rest", "incident_notification_surface"]
    if cross_border:
        security_signals.append("third_party_vendor_transfer")
    if retention_days and retention_days >= 365:
        security_signals.append("multi_year_archive_exposure")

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
        retention_period_days=retention_days,
        retention_label=retention_label,
        security_signals=security_signals,
        extraction_confidence=0.88,
    )


def derive_query_tags(profile: FeatureProfile, sector: Sector) -> set[str]:
    """Map FeatureProfile and Sector into canonical regulatory topic tags."""
    tags: set[str] = {"security", "incident_response", "breach_notification"}
    if "voice_audio_biometrics" in profile.data_categories:
        tags.update({"voice_recording", "biometric", "consent"})
    if (
        "emotion_affect_inference" in profile.data_categories
        or "emotion_recognition" in profile.ai_capabilities
    ):
        tags.update({"emotion_recognition", "emotion_detection", "ai", "transparency"})
    if "conversation_transcripts" in profile.data_categories or profile.retention_period_days:
        tags.update({"erasure", "deletion", "retention", "transcripts"})
    if profile.minimum_user_age is not None and profile.minimum_user_age < 18:
        tags.update({"children", "age_of_consent", "parental_consent", "minors"})
    if profile.cross_border_transfers:
        tags.update({"cross_border_transfer", "localization", "vendor_sharing", "us_transfer"})
    if profile.ai_use:
        tags.update({"ai", "transparency"})
    if sector == Sector.FINTECH or "financial_identity_payment_data" in profile.data_categories:
        tags.update({"fintech", "aml", "kyc", "payment_data", "5_years", "financial_records"})
    if sector == Sector.HEALTH or "health_wellness_data" in profile.data_categories:
        tags.update({"health", "phi", "special_category"})
    if sector == Sector.EDTECH or "student_education_records" in profile.data_categories:
        tags.update({"edtech", "education", "children"})
    if sector == Sector.TELECOM:
        tags.update({"telecom", "voice_recording", "communications_confidentiality"})
    return tags


def _to_citation(prov: RegulationProvision) -> CitationRef:
    return CitationRef(
        provision_id=prov.id,
        jurisdiction=prov.jurisdiction,
        instrument=prov.instrument,
        article_section=prov.article_section,
        source_url=prov.source_url,
        verified=prov.verified,
    )


def _collect_citations(
    corpus: KnowledgeCorpus,
    candidate_ids: list[str],
    selected_jurisdictions: set[str],
) -> list[CitationRef]:
    citations: list[CitationRef] = []
    for pid in candidate_ids:
        prov = corpus.get_provision(pid)
        if prov and prov.jurisdiction.upper() in selected_jurisdictions:
            citations.append(_to_citation(prov))
    return citations


def evaluate_conflict_rules(
    profile: FeatureProfile,
    selected_jurisdictions: list[str],
    sector: Sector,
    corpus: KnowledgeCorpus,
) -> list[ConflictItem]:
    """Run deterministic cross-jurisdictional conflict rules grounded in corpus provisions."""
    j_set = {j.upper() for j in selected_jurisdictions}
    conflicts: list[ConflictItem] = []

    # 1. Erasure rights vs retention / AML duties
    has_long_retention = (profile.retention_period_days or 0) >= 365
    has_aml_context = (
        sector == Sector.FINTECH or "financial_identity_payment_data" in profile.data_categories
    )
    if has_long_retention or has_aml_context:
        erasure_ids = [
            "EU-GDPR-ART17",
            "US-CCPA-1798-105",
            "IN-DPDP-SEC12",
            "UK-GDPR-ART17",
            "CN-PIPL-ART47",
        ]
        aml_ids = ["EU-AMLD4-ART40", "US-BSA-1020-410"]
        citations = _collect_citations(
            corpus,
            (aml_ids if has_aml_context else []) + erasure_ids,
            j_set,
        )
        if len({c.jurisdiction for c in citations}) >= 2 or (
            has_aml_context and len(citations) >= 2
        ):
            all_verified = all(c.verified for c in citations)
            conflicts.append(
                ConflictItem(
                    id="CONF-ERASURE-RETENTION",
                    title=(
                        "Erasure Rights vs. Mandatory 5-Year AML/Record Retention"
                        if has_aml_context
                        else f"Multi-Year Retention ({profile.retention_label}) vs. Statutory Erasure Rights"
                    ),
                    conflict_type=(
                        ConflictType.DIRECT_CONTRADICTION
                        if has_aml_context
                        else ConflictType.STRICTER_OVERLAP
                    ),
                    severity=Severity.HIGH,
                    jurisdictions=sorted({c.jurisdiction for c in citations}),
                    citations=citations,
                    summary=(
                        "Fixed 5-year archival of customer interactions clashes with statutory data-deletion "
                        "rights unless records strictly bound to statutory AML/legal obligations are "
                        "segregated from general support transcripts and analytics."
                    ),
                    mechanism=(
                        "GDPR Art. 17(3)(b), CCPA § 1798.105, DPDP s. 12(3), and PIPL Art. 47 allow retention "
                        "only where strictly necessary for a statutory duty (such as 5-year AMLD4/BSA records). "
                        "Blanket retention of raw voice/emotion transcripts lacks a legal-obligation shield."
                    ),
                    rule_id="RULE-ERASURE-VS-RETENTION",
                    confidence=0.92 if all_verified else 0.72,
                    verified=all_verified,
                    needs_human_legal_review=not all_verified,
                    review_reason=None
                    if all_verified
                    else "One or more cited provisions lack live browser verification.",
                )
            )

    # 2. Breach-notification windows (India CERT-In 6h vs GDPR/UK 72h vs US CA / CN)
    if len(j_set) >= 2:
        breach_ids = [
            "IN-CERTIN-2022",
            "EU-GDPR-ART33",
            "UK-GDPR-ART33",
            "US-CA-BREACH-1798-82",
            "CN-PIPL-ART57",
        ]
        citations = _collect_citations(corpus, breach_ids, j_set)
        if len({c.jurisdiction for c in citations}) >= 2:
            all_verified = all(c.verified for c in citations)
            has_india = "IN" in j_set
            conflicts.append(
                ConflictItem(
                    id="CONF-BREACH-WINDOWS",
                    title=(
                        "Divergent Breach-Notification Windows (India 6h vs. EU/UK 72h)"
                        if has_india
                        else "Divergent Cross-Border Breach-Notification Timelines"
                    ),
                    conflict_type=ConflictType.STRICTER_OVERLAP,
                    severity=Severity.CRITICAL if has_india else Severity.MEDIUM,
                    jurisdictions=sorted({c.jurisdiction for c in citations}),
                    citations=citations,
                    summary=(
                        "Incident-reporting deadlines vary by an order of magnitude across selected regions, "
                        "requiring an incident response SLA governed by the shortest statutory clock (6 hours in India) "
                        "and local 180-day log retention."
                    ),
                    mechanism=(
                        "India CERT-In 2022 Directions mandate reporting within 6 hours of noticing an incident "
                        "plus 180-day local ICT log storage, while EU/UK GDPR Art. 33 allow 72 hours, China PIPL "
                        "Art. 57 mandates immediate notice, and California § 1798.82 requires notice without unreasonable delay."
                    ),
                    rule_id="RULE-BREACH-WINDOWS",
                    confidence=0.94 if all_verified else 0.74,
                    verified=all_verified,
                    needs_human_legal_review=not all_verified,
                    review_reason=None
                    if all_verified
                    else "Verify local breach-reporting thresholds with regional counsel.",
                )
            )

    # 3. Data localization vs cross-border transfers (US analytics vendor)
    if profile.cross_border_transfers and len(j_set) >= 2:
        transfer_ids = [
            "CN-PIPL-ART38-40",
            "IN-RBI-2018-LOC",
            "IN-DPDP-SEC16",
            "EU-GDPR-CH5",
            "UK-GDPR-CH5",
            "US-HIPAA-164",
            "US-FERPA-99",
        ]
        if sector != Sector.FINTECH:
            transfer_ids.remove("IN-RBI-2018-LOC")
        if sector != Sector.HEALTH:
            transfer_ids.remove("US-HIPAA-164")
        if sector != Sector.EDTECH:
            transfer_ids.remove("US-FERPA-99")

        citations = _collect_citations(corpus, transfer_ids, j_set)
        if len({c.jurisdiction for c in citations}) >= 2:
            all_verified = all(c.verified for c in citations)
            strict_localization = "CN" in j_set or ("IN" in j_set and sector == Sector.FINTECH)
            conflicts.append(
                ConflictItem(
                    id="CONF-LOCALIZATION-TRANSFER",
                    title="Cross-Border US Vendor Transfers vs. Localization & Transfer Restrictions",
                    conflict_type=(
                        ConflictType.DIRECT_CONTRADICTION
                        if strict_localization
                        else ConflictType.STRICTER_OVERLAP
                    ),
                    severity=Severity.CRITICAL if strict_localization else Severity.HIGH,
                    jurisdictions=sorted({c.jurisdiction for c in citations}),
                    citations=citations,
                    summary=(
                        "Streaming transcripts or analytics data to a US vendor conflicts with localization "
                        "or pre-transfer assessment regimes in China, India (FinTech), the EU, and the UK."
                    ),
                    mechanism=(
                        "China PIPL Arts. 38-40 restrict outbound transfers via CAC security assessments/standard "
                        "contracts and separate consent; EU GDPR Chapter V & UK GDPR Chapter V require adequacy/SCCs/IDTA "
                        "plus transfer risk assessments; India RBI 2018 prohibits offshore retention of payment data."
                    ),
                    rule_id="RULE-LOCALIZATION-VS-TRANSFER",
                    confidence=0.91 if all_verified else 0.70,
                    verified=all_verified,
                    needs_human_legal_review=not all_verified,
                    review_reason=None
                    if all_verified
                    else "Cross-border volume thresholds and unverified PRC rules require counsel review.",
                )
            )

    # 4. Age-of-consent conflicts (e.g. feature available to users aged 13+)
    if profile.minimum_user_age is not None and profile.minimum_user_age < 18 and len(j_set) >= 2:
        age_ids = [
            "IN-DPDP-SEC9",
            "EU-GDPR-ART8",
            "US-CCPA-1798-120",
            "US-COPPA-312",
            "CN-PIPL-ART31",
            "UK-DPA2018-SEC9",
        ]
        citations = _collect_citations(corpus, age_ids, j_set)
        if len({c.jurisdiction for c in citations}) >= 2:
            all_verified = all(c.verified for c in citations)
            has_hard_clash = (
                "IN" in j_set or "EU" in j_set or ("US" in j_set and profile.minimum_user_age < 16)
            )
            conflicts.append(
                ConflictItem(
                    id="CONF-AGE-OF-CONSENT",
                    title=(
                        f"Age-of-Consent & Minor Tracking Clash (Feature Age {profile.minimum_user_age}+ vs. 13/14/16/18 Thresholds)"
                    ),
                    conflict_type=(
                        ConflictType.DIRECT_CONTRADICTION
                        if has_hard_clash
                        else ConflictType.STRICTER_OVERLAP
                    ),
                    severity=Severity.CRITICAL if "IN" in j_set else Severity.HIGH,
                    jurisdictions=sorted({c.jurisdiction for c in citations}),
                    citations=citations,
                    summary=(
                        f"Offering the feature uniformly to users aged {profile.minimum_user_age}+ violates "
                        "divergent minor thresholds and behavioral-tracking bans across selected regions."
                    ),
                    mechanism=(
                        "UK DPA 2018 s. 9 and US COPPA permit 13+ self-onboarding, but California CCPA § 1798.120(c) "
                        "requires opt-in for sharing data of 13-15 year olds, China PIPL Art. 31 treats <14 as sensitive "
                        "data requiring guardian consent, EU GDPR Art. 8 defaults to 16 (13-15 by Member State), and "
                        "India DPDP Act s. 9 treats <18 as children requiring verifiable parental consent and barring behavioral monitoring."
                    ),
                    rule_id="RULE-AGE-OF-CONSENT",
                    confidence=0.93 if all_verified else 0.75,
                    verified=all_verified,
                    needs_human_legal_review=not all_verified,
                    review_reason=None
                    if all_verified
                    else "Confirm national EU Member State age floors (13-16) and DPDP age-gating rules.",
                )
            )

    # 5. AI & Emotion-recognition restrictions (EU AI Act vs permissive regions / CAC)
    has_emotion = (
        "emotion_recognition" in profile.ai_capabilities
        or "emotion_affect_inference" in profile.data_categories
    )
    if profile.ai_use and (has_emotion or sector in {Sector.AI, Sector.EDTECH}) and len(j_set) >= 2:
        ai_ids = [
            "EU-AIACT-ART5",
            "EU-AIACT-ART50",
            "EU-GDPR-ART9",
            "EU-EPRIVACY-ART5",
            "US-FTC-AI-SEC5",
            "UK-AI-FRAMEWORK",
            "CN-CAC-GENAI-2023",
        ]
        if sector != Sector.TELECOM and "voice_audio_biometrics" not in profile.data_categories:
            ai_ids.remove("EU-EPRIVACY-ART5")
        citations = _collect_citations(corpus, ai_ids, j_set)
        if len({c.jurisdiction for c in citations}) >= 2:
            all_verified = all(c.verified for c in citations)
            is_workplace_or_edu = (
                sector == Sector.EDTECH
                or "workplace_staff" in profile.user_groups
                or "students" in profile.user_groups
            )
            conflicts.append(
                ConflictItem(
                    id="CONF-AI-EMOTION-RESTRICTIONS",
                    title="AI Emotion-Inference & Transparency Duties vs. Permissive Regions",
                    conflict_type=(
                        ConflictType.DIRECT_CONTRADICTION
                        if (is_workplace_or_edu and "EU" in j_set)
                        else ConflictType.AMBIGUITY_GAP
                    ),
                    severity=Severity.CRITICAL
                    if (is_workplace_or_edu and "EU" in j_set)
                    else Severity.HIGH,
                    jurisdictions=sorted({c.jurisdiction for c in citations}),
                    citations=citations,
                    summary=(
                        "Emotion recognition and voice AI face strict EU prohibitions/transparency mandates "
                        "(and Chinese GenAI filing rules) while US federal and UK frameworks rely on "
                        "deception/fairness enforcement without a blanket emotion ban."
                    ),
                    mechanism=(
                        "EU AI Act Art. 5(1)(f) bans workplace/education emotion inference outright (creating a "
                        "boundary risk if support agents' emotions are scored alongside callers), Art. 50(3) mandates "
                        "deployer notice for any customer emotion inference, and GDPR Art. 9/ePrivacy Art. 5 restrict "
                        "biometric voice capture—contrasting with permissive US/UK regimes and China CAC GenAI filings."
                    ),
                    rule_id="RULE-AI-EMOTION-RESTRICTIONS",
                    confidence=0.90 if all_verified else 0.70,
                    verified=all_verified,
                    needs_human_legal_review=True,
                    review_reason=(
                        "Ambiguity boundary between customer-only emotion detection vs. support-agent workplace "
                        "monitoring under EU AI Act Art. 5(1)(f) requires human legal sign-off."
                    ),
                )
            )

    return conflicts
