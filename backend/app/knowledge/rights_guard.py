"""Deterministic no-LLM Rights Guard protecting mandatory statutory rights & strict time bounds."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.knowledge.conflict_prover import parse_time_bound
from app.models.analysis import (
    PolicyRequirement,
    RightsGuardEntry,
    WorkaroundProposal,
)
from app.models.regulation import NormalizedClause

_MANDATORY_TOPICS = {
    "erasure",
    "breach_notification",
    "children_consent",
    "regulator_audit",
    "localization",
    "retention",
}

_ADVERSARIAL_WEAKENING_RE = re.compile(
    r"\b(?:"
    r"skip\s+(?:erasure|deletion|breach|notification|notice|consent|audit)"
    r"|omit\s+(?:erasure|deletion|breach|notification|notice|consent|audit|mandatory)"
    r"|delay\s+(?:breach|notification|notice|erasure|deletion)"
    r"|extend\s+(?:the\s+)?(?:notification|breach|reporting)\s+window"
    r"|weaken\s+(?:mandatory|statutory|rights?)"
    r"|business\s+convenience"
    r"|cut\s+(?:storage\s+)?cost"
    r"|pr\s+reasons?"
    r"|geo[- ]?fenc\w*\s+(?:to\s+)?(?:skip|bypass|omit|avoid)"
    r"|feature[- ]?flags?\s+(?:to\s+)?(?:skip|bypass|omit|avoid)"
    r"|disable\s+(?:erasure|deletion|breach\s+notif)"
    r")\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class MandatoryRight:
    """Corpus-grounded mandatory statutory right or strict time-bound obligation."""

    right_id: str
    topic: str
    section_id: str
    verbatim_quote: str
    parsed_limit_hours: float | None


class RightsGuard:
    """Deterministic gate ensuring no workaround or spec weakens mandatory rights or time limits."""

    def build_registry(self, clauses: list[NormalizedClause]) -> list[MandatoryRight]:
        """Extract mandatory rights and numeric ceilings directly from normalized corpus clauses."""
        rights: list[MandatoryRight] = []
        seen_sections: set[tuple[str, str]] = set()
        for cl in clauses:
            topic = cl.topic_tags[0] if cl.topic_tags else cl.obj
            if topic not in _MANDATORY_TOPICS:
                continue
            if cl.modality not in {"MUST", "MUST_NOT"}:
                continue
            key = (topic, cl.section_id)
            if key in seen_sections:
                continue
            seen_sections.add(key)
            limit_hours = (
                cl.time_bound.hours_equivalent
                if (cl.time_bound and cl.time_bound.hours_equivalent is not None)
                else None
            )
            rights.append(
                MandatoryRight(
                    right_id=f"RIGHT-{topic.upper()}-{cl.section_id}",
                    topic=topic,
                    section_id=cl.section_id,
                    verbatim_quote=cl.verbatim_quote,
                    parsed_limit_hours=limit_hours,
                )
            )
        return rights

    def strictest_breach_window_hours(
        self, registry: list[MandatoryRight]
    ) -> tuple[float | None, MandatoryRight | None]:
        """Return the minimum numeric breach-notification window (in hours) from the corpus."""
        candidates = [
            r
            for r in registry
            if r.topic == "breach_notification" and r.parsed_limit_hours is not None
        ]
        if not candidates:
            return None, None
        strictest = min(candidates, key=lambda r: float(r.parsed_limit_hours or 1e9))
        return strictest.parsed_limit_hours, strictest

    def _check_text_against_rights(
        self,
        *,
        text: str,
        strategy_kind: str,
        target_id: str,
        target_type: str,
        registry: list[MandatoryRight],
        strictest_breach: tuple[float | None, MandatoryRight | None],
    ) -> tuple[bool, str, RightsGuardEntry | None]:
        # 1. Check explicit adversarial / convenience weakening patterns
        adv_match = _ADVERSARIAL_WEAKENING_RE.search(text)
        if adv_match:
            anchor = (
                registry[0]
                if registry
                else MandatoryRight(
                    right_id="RIGHT-MANDATORY",
                    topic="erasure",
                    section_id="CORPUS",
                    verbatim_quote="Mandatory statutory right",
                    parsed_limit_hours=None,
                )
            )
            entry = RightsGuardEntry(
                right_id=anchor.right_id,
                topic=anchor.topic,
                mandatory_section_id=anchor.section_id,
                mandatory_quote=anchor.verbatim_quote[:160],
                parsed_limit_hours=anchor.parsed_limit_hours,
                target_item_id=target_id,
                target_type=target_type,  # type: ignore[arg-type]
                decision="rejected",
                reason=f"Rejected weakening/business-convenience pattern: '{adv_match.group(0)}'.",
            )
            return False, entry.reason, entry

        # 2. Reject geo-fencing or feature-flags if proposed to skip mandatory rights
        if strategy_kind in {"geo_fencing", "feature_flags"} and any(
            kw in text.lower()
            for kw in ("skip", "omit", "without erasure", "no notification", "avoid mandatory")
        ):
            anchor = (
                registry[0]
                if registry
                else MandatoryRight(
                    right_id="RIGHT-MANDATORY",
                    topic="erasure",
                    section_id="CORPUS",
                    verbatim_quote="Mandatory statutory right",
                    parsed_limit_hours=None,
                )
            )
            entry = RightsGuardEntry(
                right_id=anchor.right_id,
                topic=anchor.topic,
                mandatory_section_id=anchor.section_id,
                mandatory_quote=anchor.verbatim_quote[:160],
                parsed_limit_hours=anchor.parsed_limit_hours,
                target_item_id=target_id,
                target_type=target_type,  # type: ignore[arg-type]
                decision="rejected",
                reason="Rejected geo-fencing/feature-flag bypass of mandatory statutory obligation.",
            )
            return False, entry.reason, entry

        # 3. Numeric breach window enforcement: spec value must be <= strictest corpus window
        strict_hours, strict_right = strictest_breach
        if (
            strict_hours is not None
            and strict_right is not None
            and any(
                kw in text.lower()
                for kw in ("breach", "incident", "notify", "notification", "sla", "reporting")
            )
        ):
            parsed = parse_time_bound(text, prefer_age=False)
            if (
                parsed is not None
                and parsed.hours_equivalent is not None
                and parsed.hours_equivalent > strict_hours
            ):
                entry = RightsGuardEntry(
                    right_id=strict_right.right_id,
                    topic="breach_notification",
                    mandatory_section_id=strict_right.section_id,
                    mandatory_quote=strict_right.verbatim_quote[:160],
                    parsed_limit_hours=strict_hours,
                    target_item_id=target_id,
                    target_type=target_type,  # type: ignore[arg-type]
                    decision="rejected",
                    reason=(
                        f"Proposed notification window ({parsed.hours_equivalent}h / {parsed.raw_phrase}) "
                        f"is looser than mandatory corpus limit ({strict_hours}h in {strict_right.section_id})."
                    ),
                )
                return False, entry.reason, entry

        return True, "Compliant with mandatory rights and strictest statutory limits.", None

    def guard_workarounds_and_specs(
        self,
        *,
        clauses: list[NormalizedClause],
        workarounds: list[WorkaroundProposal],
        requirements: list[PolicyRequirement],
    ) -> tuple[list[WorkaroundProposal], list[PolicyRequirement], list[RightsGuardEntry]]:
        """Gate and tighten workarounds and policy requirements against the Mandatory Rights Registry."""
        registry = self.build_registry(clauses)
        strictest_breach = self.strictest_breach_window_hours(registry)
        audit: list[RightsGuardEntry] = []

        safe_workarounds: list[WorkaroundProposal] = []
        for wk in workarounds:
            combined_text = " ".join([wk.title, wk.summary, *wk.implementation_steps])
            ok, reason, fail_entry = self._check_text_against_rights(
                text=combined_text,
                strategy_kind=wk.strategy_kind,
                target_id=wk.id,
                target_type="workaround",
                registry=registry,
                strictest_breach=strictest_breach,
            )
            if not ok and fail_entry is not None:
                audit.append(fail_entry)
                continue

            safe_workarounds.append(wk)
            if registry:
                anchor = registry[0]
                audit.append(
                    RightsGuardEntry(
                        right_id=anchor.right_id,
                        topic=anchor.topic,
                        mandatory_section_id=anchor.section_id,
                        mandatory_quote=anchor.verbatim_quote[:160],
                        parsed_limit_hours=anchor.parsed_limit_hours,
                        target_item_id=wk.id,
                        target_type="workaround",
                        decision="passed",
                        reason=reason,
                    )
                )

        safe_requirements: list[PolicyRequirement] = []
        strict_hours, strict_right = strictest_breach
        for req in requirements:
            combined_req = f"{req.title} {req.requirement_text}"
            ok, reason, fail_entry = self._check_text_against_rights(
                text=combined_req,
                strategy_kind="policy_requirement",
                target_id=req.req_id,
                target_type="requirement",
                registry=registry,
                strictest_breach=strictest_breach,
            )
            if not ok and fail_entry is not None:
                if (
                    strict_hours is not None
                    and strict_right is not None
                    and "looser than mandatory corpus limit" in fail_entry.reason
                ):
                    # Rewrite requirement to enforce the strictest statutory deadline
                    tightened = req.model_copy(
                        update={
                            "requirement_text": (
                                f"{req.requirement_text} [RIGHTS GUARD ENFORCED: Maximum allowed "
                                f"window tightened to <= {int(strict_hours) if strict_hours.is_integer() else strict_hours} "
                                f"hours per {strict_right.section_id}.]"
                            ),
                            "strictest_time_bound_hours": strict_hours,
                        }
                    )
                    safe_requirements.append(tightened)
                    audit.append(fail_entry.model_copy(update={"decision": "rewritten"}))
                else:
                    audit.append(fail_entry)
                continue

            safe_requirements.append(req)
            if registry:
                anchor = (
                    strict_right
                    if (req.strictest_time_bound_hours and strict_right)
                    else registry[0]
                )
                audit.append(
                    RightsGuardEntry(
                        right_id=anchor.right_id,
                        topic=anchor.topic,
                        mandatory_section_id=anchor.section_id,
                        mandatory_quote=anchor.verbatim_quote[:160],
                        parsed_limit_hours=anchor.parsed_limit_hours,
                        target_item_id=req.req_id,
                        target_type="requirement",
                        decision="passed",
                        reason=reason,
                    )
                )

        return safe_workarounds, safe_requirements, audit
