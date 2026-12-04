"""Versioned Simulated Amendment Engine with dependency graph & selective re-evaluation."""

from __future__ import annotations

from datetime import UTC, datetime

from app.knowledge.citation_verifier import CitationVerifier, extract_verbatim_span
from app.knowledge.conflict_prover import (
    OntologyRule,
    normalize_sections_to_clauses,
    prove_conflicts_from_clauses,
)
from app.knowledge.corpus_adapter import KnowledgeCorpus, build_knowledge_corpus
from app.knowledge.retrieval import TaxonomyDefinition
from app.knowledge.rights_guard import RightsGuard
from app.models.analysis import (
    AmendmentInput,
    AmendmentOperation,
    AnalysisReport,
    PolicyRequirement,
    SpecDiff,
    SpecVersionBundle,
    WorkaroundProposal,
)
from app.models.regulation import CorpusSection


class CorpusOverlay:
    """Versioned overlay leaving original KnowledgeCorpus sections strictly immutable."""

    def __init__(self, base_corpus: KnowledgeCorpus) -> None:
        self._base = base_corpus
        self._overrides: dict[str, CorpusSection | None] = {}

    def apply(self, amendment: AmendmentInput) -> CorpusSection | None:
        """Apply modify, insert, or repeal on the overlay without mutating base corpus."""
        if amendment.operation == AmendmentOperation.REPEAL:
            if amendment.target_section_id not in self._base.sections_by_id and (
                amendment.target_section_id not in self._overrides
            ):
                raise ValueError(
                    f"Cannot repeal unknown section_id '{amendment.target_section_id}'."
                )
            self._overrides[amendment.target_section_id] = None
            return None

        if amendment.operation == AmendmentOperation.MODIFY:
            base_sec = self._overrides.get(amendment.target_section_id) or self._base.get_section(
                amendment.target_section_id
            )
            if base_sec is None:
                raise ValueError(
                    f"Cannot modify unknown section_id '{amendment.target_section_id}'."
                )
            if not amendment.new_text.strip():
                raise ValueError("MODIFY amendment requires non-empty new_text.")
            updated = base_sec.model_copy(
                update={
                    "verbatim_text": amendment.new_text.strip(),
                    "is_amended": True,
                    "amendment_label": amendment.label or "SIMULATED AMENDMENT",
                }
            )
            self._overrides[amendment.target_section_id] = updated
            return updated

        # INSERT
        if not amendment.new_text.strip():
            raise ValueError("INSERT amendment requires non-empty new_text.")
        jurisdiction = (amendment.jurisdiction or "SIM").upper()
        inserted = CorpusSection(
            section_id=amendment.target_section_id,
            jurisdiction=jurisdiction,
            jurisdiction_name=amendment.jurisdiction_name or jurisdiction,
            instrument=amendment.instrument or f"Simulated Amendment ({amendment.label})",
            section_number=amendment.section_number or amendment.target_section_id,
            verbatim_text=amendment.new_text.strip(),
            source_url=f"simulated-amendment://{amendment.id}",
            source_format="simulated",
            retrieved_at=datetime.now(tz=UTC).isoformat(),
            source_sha256="",
            attribution=amendment.label or "SIMULATED AMENDMENT",
            synthetic=False,
            is_amended=True,
            amendment_label=amendment.label or "SIMULATED AMENDMENT",
        )
        self._overrides[inserted.section_id] = inserted
        return inserted

    def materialize(self) -> KnowledgeCorpus:
        """Build an effective KnowledgeCorpus merging base corpus and overlay."""
        effective: list[CorpusSection] = []
        for sid, sec in self._base.sections_by_id.items():
            if sid in self._overrides:
                override = self._overrides[sid]
                if override is not None:
                    effective.append(override)
            else:
                effective.append(sec)
        for sid, override in self._overrides.items():
            if sid not in self._base.sections_by_id and override is not None:
                effective.append(override)
        return build_knowledge_corpus(effective, self._base.corpus_source)


class DependencyGraph:
    """Maps section IDs to dependent conflicts, workarounds, and policy requirements."""

    def __init__(self, report: AnalysisReport) -> None:
        self.section_to_conflicts: dict[str, set[str]] = {}
        self.section_to_workarounds: dict[str, set[str]] = {}
        self.section_to_requirements: dict[str, set[str]] = {}

        for conf in report.conflicts:
            for sid in conf.dependency_section_ids or [c.section_id for c in conf.citations]:
                self.section_to_conflicts.setdefault(sid, set()).add(conf.id)

        for wk in report.workarounds:
            for sid in wk.dependency_section_ids or [c.section_id for c in wk.citations]:
                self.section_to_workarounds.setdefault(sid, set()).add(wk.id)

        for req in report.policy_requirements:
            for sid in req.dependency_section_ids or [c.section_id for c in req.citations]:
                self.section_to_requirements.setdefault(sid, set()).add(req.req_id)

    def impacted_items(self, target_section_id: str) -> tuple[set[str], set[str], set[str]]:
        """Return (conflict_ids, workaround_ids, requirement_ids) directly dependent on section."""
        return (
            set(self.section_to_conflicts.get(target_section_id, set())),
            set(self.section_to_workarounds.get(target_section_id, set())),
            set(self.section_to_requirements.get(target_section_id, set())),
        )


def apply_amendment_and_diff(
    *,
    report: AnalysisReport,
    base_corpus: KnowledgeCorpus,
    amendment: AmendmentInput,
    taxonomy: TaxonomyDefinition,
    ontology: list[OntologyRule],
) -> tuple[AnalysisReport, SpecDiff]:
    """Selectively re-evaluate ONLY items impacted by amendment while keeping unaffected items untouched."""
    overlay = CorpusOverlay(base_corpus)
    # Replay any already-applied amendments from previous spec versions if present
    for ver in report.spec_versions:
        if ver.diff_from_previous is not None:
            overlay.apply(ver.diff_from_previous.amendment)
    overlay.apply(amendment)
    amended_corpus = overlay.materialize()

    dep_graph = DependencyGraph(report)
    impacted_conf_ids, impacted_wk_ids, impacted_req_ids = dep_graph.impacted_items(
        amendment.target_section_id
    )

    # Preserve unaffected conflicts, workarounds, and requirements VERBATIM (no recomputation!)
    unaffected_conflicts = [c for c in report.conflicts if c.id not in impacted_conf_ids]
    unaffected_workarounds = [w for w in report.workarounds if w.id not in impacted_wk_ids]
    unaffected_reqs = [r for r in report.policy_requirements if r.req_id not in impacted_req_ids]

    # Collect active retrieved sections + amended/inserted section
    retrieved_ids: set[str] = {
        sid for entry in report.retrieval_log for sid in entry.section_ids_returned
    }
    if amendment.operation != AmendmentOperation.REPEAL:
        retrieved_ids.add(amendment.target_section_id)
    else:
        retrieved_ids.discard(amendment.target_section_id)

    # Re-normalize ONLY clauses needed for impacted/new checks (using current overlay sections)
    active_sections = [
        amended_corpus.sections_by_id[sid]
        for sid in sorted(retrieved_ids)
        if sid in amended_corpus.sections_by_id
    ]
    re_clauses = normalize_sections_to_clauses(
        active_sections,
        taxonomy,
        report.feature_profile,
        report.sector,
    )
    _, candidate_conflicts = prove_conflicts_from_clauses(
        clauses=re_clauses,
        ontology=ontology,
        profile=report.feature_profile,
        sector=report.sector,
        corpus=amended_corpus,
    )

    # Keep only recomputed conflicts that touch the amended section ID
    recomputed_conflicts = [
        c for c in candidate_conflicts if amendment.target_section_id in c.dependency_section_ids
    ]

    # Build new/updated policy requirements strictly for newly impacted conflicts
    new_or_updated_reqs: list[PolicyRequirement] = []
    new_or_updated_wks: list[WorkaroundProposal] = []
    next_req_num = len(report.policy_requirements) + 1
    rights_guard = RightsGuard()
    registry = rights_guard.build_registry(re_clauses)
    strictest_hours, _ = rights_guard.strictest_breach_window_hours(registry)

    amended_sec = amended_corpus.get_section(amendment.target_section_id)
    if amended_sec is not None:
        cite = extract_verbatim_span(amended_sec, 0, min(320, len(amended_sec.verbatim_text)))
        if recomputed_conflicts or impacted_req_ids:
            req_id = f"REQ-{next_req_num:03d}"
            win_clause = (
                f" Enforce strictest deadline <= {int(strictest_hours) if strictest_hours.is_integer() else strictest_hours} hours."
                if strictest_hours is not None
                else ""
            )
            new_or_updated_reqs.append(
                PolicyRequirement(
                    req_id=req_id,
                    title=f"[SIMULATED AMENDMENT] Compliance Control for {amended_sec.section_id}",
                    requirement_text=(
                        f"Implement amended obligation from {amended_sec.instrument} "
                        f"{amended_sec.section_number}.{win_clause}"
                    ),
                    citations=[cite],
                    linked_conflict_ids=[c.id for c in recomputed_conflicts],
                    linked_workaround_ids=[],
                    strictest_time_bound_hours=strictest_hours,
                    dependency_section_ids=[amended_sec.section_id],
                    version_created=(report.architecture_spec.version + 1),
                )
            )
            new_or_updated_wks.append(
                WorkaroundProposal(
                    id=f"WK-AMEND-{len(report.workarounds) + 1}",
                    rank=1,
                    status="supported",
                    strategy_kind="strictest_common_denominator",
                    title=f"[SIMULATED AMENDMENT] Synchronized Enforcement for {amended_sec.section_id}",
                    summary=(
                        f"Update regional pipeline and SLA enforcement to satisfy amended "
                        f"{amended_sec.section_number} without weakening any mandatory right."
                    ),
                    addresses_conflict_ids=[c.id for c in recomputed_conflicts],
                    citations=[cite],
                    implementation_steps=[
                        f"Enforce updated clause from {amended_sec.section_id} at ingestion/orchestration layer.",
                    ],
                    trade_offs=["Requires re-validation of affected regional SLA pipelines."],
                    residual_risk=recomputed_conflicts[0].severity
                    if recomputed_conflicts
                    else report.risk_breakdown.risk_level,
                    engineering_effort="medium",
                    effectiveness_score=91,
                    dependency_section_ids=[amended_sec.section_id],
                )
            )

    # Gate newly recomputed items through CitationVerifier and RightsGuard
    verifier = CitationVerifier()
    _, ver_new_confs, ver_new_wks, ver_new_reqs, new_audit, new_dropped = verifier.gate_outputs(
        corpus=amended_corpus,
        retrieved_section_ids=retrieved_ids,
        matrix=[],
        conflicts=recomputed_conflicts,
        workarounds=new_or_updated_wks,
        requirements=new_or_updated_reqs,
    )
    safe_new_wks, safe_new_reqs, rg_audit = rights_guard.guard_workarounds_and_specs(
        clauses=re_clauses,
        workarounds=ver_new_wks,
        requirements=ver_new_reqs,
    )

    final_conflicts = unaffected_conflicts + ver_new_confs
    final_workarounds = unaffected_workarounds + safe_new_wks
    final_reqs = unaffected_reqs + safe_new_reqs

    old_conf_titles = {c.title: c for c in report.conflicts}
    new_conf_titles = {c.title: c for c in final_conflicts}
    resolved_ids = [c.id for t, c in old_conf_titles.items() if t not in new_conf_titles]
    new_conf_ids = [c.id for t, c in new_conf_titles.items() if t not in old_conf_titles]
    changed_conf_ids = [
        c.id
        for t, c in new_conf_titles.items()
        if t in old_conf_titles and c.proof.conclusion != old_conf_titles[t].proof.conclusion
    ]

    old_ver = report.architecture_spec.version
    new_ver = old_ver + 1
    new_arch = report.architecture_spec.model_copy(update={"version": new_ver})

    diff = SpecDiff(
        from_version=old_ver,
        to_version=new_ver,
        amendment=amendment,
        label=amendment.label or "SIMULATED AMENDMENT",
        impacted_section_ids=[amendment.target_section_id],
        impacted_item_ids=sorted(impacted_conf_ids | impacted_wk_ids | impacted_req_ids),
        unaffected_item_ids=sorted(
            [c.id for c in unaffected_conflicts]
            + [w.id for w in unaffected_workarounds]
            + [r.req_id for r in unaffected_reqs]
        ),
        new_conflict_ids=new_conf_ids,
        resolved_conflict_ids=resolved_ids,
        changed_conflict_ids=changed_conf_ids,
        new_requirement_ids=[r.req_id for r in safe_new_reqs],
        modified_requirement_ids=[],
        unchanged_requirement_ids=[r.req_id for r in unaffected_reqs],
        summary=(
            f"[SIMULATED AMENDMENT {amendment.label}] Applied {amendment.operation.value} on "
            f"{amendment.target_section_id}: {len(impacted_conf_ids)} conflict(s) & "
            f"{len(impacted_req_ids)} requirement(s) re-evaluated; {len(unaffected_reqs)} unaffected "
            f"requirement(s) preserved untouched (v{old_ver} -> v{new_ver})."
        ),
    )

    bundle = SpecVersionBundle(
        version=new_ver,
        label=f"v{new_ver} ({amendment.label})",
        created_at=datetime.now(tz=UTC).isoformat(),
        conflicts=final_conflicts,
        workarounds=final_workarounds,
        architecture_spec=new_arch,
        policy_requirements=final_reqs,
        diff_from_previous=diff,
    )

    updated_report = report.model_copy(
        update={
            "normalized_clauses": re_clauses,
            "conflicts": final_conflicts,
            "workarounds": final_workarounds,
            "architecture_spec": new_arch,
            "policy_requirements": final_reqs,
            "spec_versions": [*report.spec_versions, bundle],
            "latest_diff": diff,
            "citation_audit": [*report.citation_audit, *new_audit],
            "rights_guard_audit": [*report.rights_guard_audit, *rg_audit],
            "ungrounded_dropped_count": report.ungrounded_dropped_count + new_dropped,
        }
    )
    return updated_report, diff
