"""Deterministic no-LLM Citation Verifier gating all claims, obligations, conflicts, and specs."""

from __future__ import annotations

import re
import unicodedata

from app.knowledge.corpus_adapter import KnowledgeCorpus
from app.models.analysis import (
    AgentClaimDraft,
    CitationAuditEntry,
    CitationSpanRef,
    ConflictItem,
    ObligationMatrixEntry,
    PolicyRequirement,
    WorkaroundProposal,
)
from app.models.regulation import CorpusSection

_WS_RE = re.compile(r"\s+")


def normalize_for_citation_match(text: str) -> str:
    """Normalize text via Unicode NFC and whitespace-collapse only."""
    return _WS_RE.sub(" ", unicodedata.normalize("NFC", text)).strip()


def extract_verbatim_span(
    section: CorpusSection, char_start: int, char_end: int
) -> CitationSpanRef:
    """Slice verbatim text directly from the stored section (agents never write quotes)."""
    text = section.verbatim_text
    safe_start = max(0, min(char_start, max(0, len(text) - 1)))
    safe_end = max(safe_start + 1, min(char_end, len(text)))
    quote = text[safe_start:safe_end].strip()
    if not quote:
        quote = text[: min(300, len(text))].strip()
        safe_start = 0
        safe_end = len(quote)

    return CitationSpanRef(
        section_id=section.section_id,
        jurisdiction=section.jurisdiction,
        instrument=section.instrument,
        section_number=section.section_number,
        char_start=safe_start,
        char_end=safe_end,
        verbatim_quote=quote,
        source_url=section.source_url,
    )


def find_keyword_span(
    section: CorpusSection, keywords: list[str], max_len: int = 380
) -> tuple[int, int]:
    """Locate a sentence/clause span around the strongest keyword match inside section.verbatim_text."""
    text = section.verbatim_text
    lower = text.lower()
    hit_idx = -1
    for kw in keywords:
        idx = lower.find(kw.lower())
        if idx != -1:
            hit_idx = idx
            break
    if hit_idx == -1:
        end = min(len(text), max_len)
        dot = text.rfind(". ", 0, end)
        return 0, (dot + 1 if dot > 60 else end)

    # Expand backwards to sentence boundary or start, forwards to sentence end.
    sent_start = max(
        0, text.rfind(". ", 0, hit_idx) + 2 if text.rfind(". ", 0, hit_idx) != -1 else 0
    )
    sent_end = text.find(". ", hit_idx)
    if sent_end == -1 or (sent_end + 1 - sent_start) > max_len:
        sent_end = min(len(text), sent_start + max_len)
    else:
        sent_end += 1
    return sent_start, max(sent_start + 1, sent_end)


class CitationVerifier:
    """Deterministic citation gate (zero LLM calls). Any ungrounded item is dropped and audited."""

    def verify_citation(
        self,
        ref: CitationSpanRef,
        corpus: KnowledgeCorpus,
        retrieved_section_ids: set[str],
    ) -> tuple[bool, str]:
        """Verify section_id exists, is in retrieval log, and quote matches verbatim corpus text."""
        sec = corpus.get_section(ref.section_id)
        if sec is None:
            return False, f"Section '{ref.section_id}' does not exist in active corpus."
        if ref.section_id not in retrieved_section_ids:
            return (
                False,
                f"Section '{ref.section_id}' was not retrieved in the current analysis run.",
            )

        norm_quote = normalize_for_citation_match(ref.verbatim_quote)
        norm_section = normalize_for_citation_match(sec.verbatim_text)
        if not norm_quote:
            return False, "Empty citation quote."
        if norm_quote not in norm_section:
            return (
                False,
                f"Quote does not match verbatim corpus text for '{ref.section_id}'.",
            )
        return True, "Verified exact corpus substring from current run."

    def verify_agent_claims(
        self,
        drafts: list[AgentClaimDraft],
        corpus: KnowledgeCorpus,
        retrieved_section_ids: set[str],
    ) -> tuple[list[CitationSpanRef], list[CitationAuditEntry]]:
        """Convert agent span drafts into verified CitationSpanRef items; drop any invalid/fake claims."""
        verified: list[CitationSpanRef] = []
        audit: list[CitationAuditEntry] = []

        for draft in drafts:
            sec = corpus.get_section(draft.section_id)
            if sec is None:
                audit.append(
                    CitationAuditEntry(
                        item_type="agent_claim",
                        item_id=draft.claim_id,
                        section_id=draft.section_id,
                        status="rejected",
                        reason=f"Fabricated or unknown section_id '{draft.section_id}'.",
                        quote_preview=(draft.claimed_quote or "")[:120],
                    )
                )
                continue

            if draft.claimed_quote is not None:
                norm_claimed = normalize_for_citation_match(draft.claimed_quote)
                norm_sec = normalize_for_citation_match(sec.verbatim_text)
                if not norm_claimed or norm_claimed not in norm_sec:
                    audit.append(
                        CitationAuditEntry(
                            item_type="agent_claim",
                            item_id=draft.claim_id,
                            section_id=draft.section_id,
                            status="rejected",
                            reason="Agent-supplied quote does not match stored corpus text verbatim.",
                            quote_preview=draft.claimed_quote[:120],
                        )
                    )
                    continue

            extracted = extract_verbatim_span(sec, draft.char_start, draft.char_end)
            ok, reason = self.verify_citation(extracted, corpus, retrieved_section_ids)
            if not ok:
                audit.append(
                    CitationAuditEntry(
                        item_type="agent_claim",
                        item_id=draft.claim_id,
                        section_id=draft.section_id,
                        status="rejected",
                        reason=reason,
                        quote_preview=extracted.verbatim_quote[:120],
                    )
                )
                continue

            verified.append(extracted)
            audit.append(
                CitationAuditEntry(
                    item_type="agent_claim",
                    item_id=draft.claim_id,
                    section_id=draft.section_id,
                    status="verified",
                    reason=reason,
                    quote_preview=extracted.verbatim_quote[:120],
                )
            )
        return verified, audit

    def gate_outputs(
        self,
        *,
        corpus: KnowledgeCorpus,
        retrieved_section_ids: set[str],
        matrix: list[ObligationMatrixEntry],
        conflicts: list[ConflictItem],
        workarounds: list[WorkaroundProposal],
        requirements: list[PolicyRequirement],
    ) -> tuple[
        list[ObligationMatrixEntry],
        list[ConflictItem],
        list[WorkaroundProposal],
        list[PolicyRequirement],
        list[CitationAuditEntry],
        int,
    ]:
        """Gate every obligation, conflict, workaround, and requirement; drop uncited failures."""
        audit: list[CitationAuditEntry] = []
        dropped = 0

        verified_matrix: list[ObligationMatrixEntry] = []
        for entry in matrix:
            ok, reason = self.verify_citation(entry.citation, corpus, retrieved_section_ids)
            audit.append(
                CitationAuditEntry(
                    item_type="obligation",
                    item_id=f"{entry.jurisdiction}:{entry.section_id}",
                    section_id=entry.section_id,
                    status="verified" if ok else "rejected",
                    reason=reason,
                    quote_preview=entry.citation.verbatim_quote[:120],
                )
            )
            if ok:
                verified_matrix.append(entry)
            else:
                dropped += 1

        verified_conflicts: list[ConflictItem] = []
        for conf in conflicts:
            valid_cites: list[CitationSpanRef] = []
            all_premises_ok = True
            for cite in conf.citations:
                ok, reason = self.verify_citation(cite, corpus, retrieved_section_ids)
                if ok:
                    valid_cites.append(cite)
                else:
                    audit.append(
                        CitationAuditEntry(
                            item_type="conflict",
                            item_id=conf.id,
                            section_id=cite.section_id,
                            status="rejected",
                            reason=reason,
                            quote_preview=cite.verbatim_quote[:120],
                        )
                    )
                    all_premises_ok = False
            for prem in conf.proof.premises:
                if prem.kind == "verbatim_clause":
                    if not prem.section_id or not prem.verbatim_quote:
                        all_premises_ok = False
                        continue
                    sec = corpus.get_section(prem.section_id)
                    if (
                        sec is None
                        or prem.section_id not in retrieved_section_ids
                        or normalize_for_citation_match(prem.verbatim_quote)
                        not in normalize_for_citation_match(sec.verbatim_text)
                    ):
                        all_premises_ok = False
                        audit.append(
                            CitationAuditEntry(
                                item_type="conflict",
                                item_id=conf.id,
                                section_id=prem.section_id,
                                status="rejected",
                                reason="Conflict proof premise failed verbatim corpus verification.",
                                quote_preview=(prem.verbatim_quote or "")[:120],
                            )
                        )
            if all_premises_ok and len(valid_cites) >= 2:
                verified_conflicts.append(conf)
                audit.append(
                    CitationAuditEntry(
                        item_type="conflict",
                        item_id=conf.id,
                        section_id=",".join(c.section_id for c in valid_cites),
                        status="verified",
                        reason="All conflict citations and proof premises verified verbatim.",
                        quote_preview=valid_cites[0].verbatim_quote[:120],
                    )
                )
            else:
                dropped += 1

        verified_workarounds: list[WorkaroundProposal] = []
        for wk in workarounds:
            if wk.status == "irreducible_conflict":
                verified_workarounds.append(wk)
                continue
            kept_cites: list[CitationSpanRef] = []
            for cite in wk.citations:
                ok, reason = self.verify_citation(cite, corpus, retrieved_section_ids)
                if ok:
                    kept_cites.append(cite)
                else:
                    audit.append(
                        CitationAuditEntry(
                            item_type="workaround",
                            item_id=wk.id,
                            section_id=cite.section_id,
                            status="rejected",
                            reason=reason,
                            quote_preview=cite.verbatim_quote[:120],
                        )
                    )
            if kept_cites:
                verified_workarounds.append(wk.model_copy(update={"citations": kept_cites}))
                audit.append(
                    CitationAuditEntry(
                        item_type="workaround",
                        item_id=wk.id,
                        section_id=kept_cites[0].section_id,
                        status="verified",
                        reason="Supporting workaround citations verified verbatim.",
                        quote_preview=kept_cites[0].verbatim_quote[:120],
                    )
                )
            else:
                dropped += 1

        verified_reqs: list[PolicyRequirement] = []
        for req in requirements:
            kept_cites = []
            for cite in req.citations:
                ok, reason = self.verify_citation(cite, corpus, retrieved_section_ids)
                if ok:
                    kept_cites.append(cite)
                else:
                    audit.append(
                        CitationAuditEntry(
                            item_type="requirement",
                            item_id=req.req_id,
                            section_id=cite.section_id,
                            status="rejected",
                            reason=reason,
                            quote_preview=cite.verbatim_quote[:120],
                        )
                    )
            if kept_cites:
                verified_reqs.append(req.model_copy(update={"citations": kept_cites}))
                audit.append(
                    CitationAuditEntry(
                        item_type="requirement",
                        item_id=req.req_id,
                        section_id=kept_cites[0].section_id,
                        status="verified",
                        reason="Policy requirement citation verified verbatim.",
                        quote_preview=kept_cites[0].verbatim_quote[:120],
                    )
                )
            else:
                dropped += 1

        return (
            verified_matrix,
            verified_conflicts,
            verified_workarounds,
            verified_reqs,
            audit,
            dropped,
        )
