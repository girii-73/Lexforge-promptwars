# LexForge Architecture

## System Overview

LexForge is a corpus-agnostic, multi-agent legal-engineering conflict resolver designed around five strict invariants:

1. **Corpus-Only Law**: Zero statutes, section numbers, or legal facts are hardcoded in code, prompts, or UI. Every regulatory scope (`jurisdictions`, `instruments`, demo presets) derives dynamically from the loaded corpus (`CORPUS_DIR` or live upload).
2. **Verbatim Citations by Construction**: Agents return only `section_id` + character spans. A deterministic no-LLM `CitationVerifier` slices verbatim quotes from stored sections and rejects any ungrounded or non-retrieved claim.
3. **Formal Conflict Proofs**: Every detected conflict compiles into an auditable `ConflictProof` with numbered verbatim premises, extracted `feature_facts`, step-by-step ontology derivation (`ontology.json`), and a provable conclusion (`Cannot be satisfied simultaneously because ...`).
4. **Immutable Mandatory Statutory Rights**: A deterministic no-LLM `RightsGuard` blocks or tightens any workaround or policy requirement that would weaken, delay, condition, or omit mandatory statutory rights or strict numeric notification/retention windows.
5. **Versioned Spec & Mid-Run Simulated Amendments**: An immutable `CorpusOverlay` and `DependencyGraph` selectively re-evaluate only impacted items (`v1 -> v2 -> ...`) on `SIMULATED AMENDMENT` events, whether injected post-run or mid-run during live SSE streaming.

```mermaid
flowchart TD
    UI["Next.js App Router UI (:3000)"] -->|"POST /api/corpus (upload)"| API["FastAPI API & Security Layer (:8000)"]
    UI -->|"POST /api/analyze/stream (SSE)"| API
    UI -->|"POST /api/amendments (SIMULATED AMENDMENT)"| API
    API --> ORCH["1. Orchestrator Agent (with checkpoint queue)"]
    ORCH -->|"SHA-256 Cache Hit?"| CACHE["LRU Cache (feature, jurisdictions, sector, corpus_fingerprint)"]
    ORCH -->|"Delimited Untrusted Input"| FP["2. Feature Profiler Agent"]
    FP -->|"FeatureProfile + feature_facts"| PARALLEL["asyncio.gather + per-agent timeout"]
    PARALLEL --> JA["3. Parallel Jurisdiction Analysts (1 per corpus jurisdiction)"]
    PARALLEL --> SS["4. Sector Specialist Agent"]
    JA & SS -->|"Taxonomy + BM25 (logged to retrieval_log)"| ADAPTER["Corpus Adapter & Retrieval"]
    ADAPTER <--> CORPUS[("CORPUS_DIR / Uploaded Corpus (.json/.md/.txt/.html/.pdf)")]
    PARALLEL --> CD["5. Conflict Detector + Formal Conflict Prover (ontology.json)"]
    CD --> RS["6. Resolution Strategist (Corpus-backed Technical Workarounds)"]
    RS --> VC["7. Verifier / Critic + CitationVerifier + RightsGuard"]
    VC --> RC["8. Report Composer (v1 Architecture Spec + REQ-001+ + Risk + MD/JSON)"]
    ORCH -->|"Mid-run or Post-run Diff"| AMD["Amendment Engine (CorpusOverlay + DependencyGraph -> SpecDiff v1->v2)"]
    RC --> UI
    AMD --> UI
```

---

## Corpus Ingestion Format & Provenance Schema

`backend/app/knowledge/corpus_adapter.py` loads files from `CORPUS_DIR` (default `./corpus`) or uploaded via `POST /api/corpus` (`ingest_uploaded_files`):

- **Structured `.json` (Starter or Custom Corpus)**:
  ```json
  {
    "corpus_source": "Team-compiled starter corpus (official public texts)",
    "generated_at": "2026-12-04T06:38:29.620357+00:00",
    "sections": [
      {
        "section_id": "STABLE-UPPER-ID",
        "jurisdiction": "ISO_OR_REGION_CODE",
        "jurisdiction_name": "Human-readable Region Name",
        "instrument": "Official Instrument Title",
        "section_number": "Article / Section / Direction Number",
        "verbatim_text": "Unmodified extracted statutory text (Unicode NFC)",
        "source_url": "https://official-public-source.example/...",
        "source_format": "eurlex_xhtml | ecfr_xml | justice_xml | pdf | html | json | md | txt",
        "retrieved_at": "ISO-8601 UTC timestamp",
        "source_sha256": "SHA-256 hex digest of raw downloaded source bytes",
        "attribution": "Source agency and reuse licence notice",
        "synthetic": false
      }
    ]
  }
  ```
- **Unstructured `.md`, `.txt`, `.html`, and text-based `.pdf`**:
  - HTML extracts structural block text (`_HtmlSectionExtractor`), ignoring `<script>`, `<style>`, and `<noscript>`.
  - Text-based PDFs extract text via `pypdf.PdfReader`.
  - Plain text is split along headings/section boundaries (`Article`, `Section`, `Clause`, `Direction`, `Paragraph`, `Rule`, `§`) with deterministic section IDs via `_stable_section_id(jurisdiction, instrument, section_number)` while keeping extracted text unmodified.
- **Empty & Synthetic Guards**:
  - `EmptyCorpusError` fails loudly on startup (`load_corpus`) or upload (`HTTP 422`) whenever zero sections are present.
  - Sections marked `synthetic: true` are rejected at runtime (`allow_synthetic=False`) so test-only fictional fixtures never leak into application outputs.

---

## Component Boundaries

### 1. Knowledge & Deterministic Gate Layer (`backend/app/knowledge/`)
- `corpus_adapter.py`: Format-agnostic `.json/.md/.txt/.html/.pdf` ingestion, SHA-256 fingerprinting, dynamic corpus-derived preset generation, and empty-corpus checks.
- `retrieval.py`: Maps generic obligation categories (`backend/data/taxonomy.json` — zero statute names) + Okapi `BM25Retriever` (`top_k=12`) and records every query + returned `section_ids_returned` into the per-run `retrieval_log`.
- `citation_verifier.py`: Deterministic no-LLM `CitationVerifier` verifying `(a)` `section_id` exists in the active corpus overlay, `(b)` `char_start..char_end` or `verbatim_quote` matches normalized (NFC + whitespace-collapsed) corpus text, and `(c)` `section_id` appears in `retrieval_log` (when non-amended). Unverified items are dropped and recorded in `citation_audit`.
- `conflict_prover.py`: Normalizes corpus sentences into typed `NormalizedClause` records (`MUST`, `MUST_NOT`, `MAY`, `action`, `obj`, `condition`, `time_bound`) and compiles `ClauseMatrixCell` + formal `ConflictProof` objects against mutually exclusive action pairs defined in `backend/data/ontology.json`.
- `rights_guard.py`: Deterministic no-LLM `RightsGuard` building a `MandatoryRight` registry (protected topics: `erasure`, `breach_notification`, `children_consent`, `regulator_audit`, `localization`, `retention`; plus strict numeric hour limits) and rejecting or rewriting any workaround or `PolicyRequirement` containing convenience bypasses (`_ADVERSARIAL_WEAKENING_RE`) or weaker/omitted time bounds.
- `amendment_engine.py`:
  - `CorpusOverlay`: Applies `MODIFY`, `INSERT`, or `REPEAL` without mutating the base `KnowledgeCorpus`.
  - `DependencyGraph`: Maps `section_id -> {conflict_id, workaround_id, req_id}`.
  - `apply_amendment_and_diff()`: Re-evaluates ONLY impacted dependency items, preserves untouched items verbatim, rebuilds impacted architecture/policy specs (`v1 -> v2`), and outputs a structured `SpecDiff`.

### 2. LLM Layer (`backend/app/llm/`)
- `base.py`: `LLMProvider` interface, `<UNTRUSTED_FEATURE_DESCRIPTION>` delimiter neutralization, `ANTI_INJECTION_DIRECTIVE`, and `TokenBudgetTracker`.
- `mock_provider.py`: Offline deterministic provider driven exclusively by corpus sections and deterministic provers.
- `gemini_provider.py`: Server-side Gemini REST client with strict Pydantic validation, exponential backoff retries, timeouts, and token accounting.
- `cache.py`: Thread/async-safe bounded LRU cache keyed by SHA-256 of canonicalized `(feature, sorted(jurisdictions), sector, provider_mode, corpus_fingerprint)`.

### 3. Multi-Agent Layer (`backend/app/agents/`)
1. `orchestrator.py` (`LexForgeOrchestrator`): Plans execution, checks LRU cache, spawns parallel analysts via `asyncio.gather` + `asyncio.wait_for`, exposes checkpoint hooks for mid-run `SIMULATED AMENDMENT` injection, and streams typed SSE events (`run_started`, `trace`, `amendment_received`, `impact_analysis`, `re_evaluating`, `spec_diff`, `report`).
2. `feature_profiler.py` (`FeatureProfilerAgent`): Extracts structured `FeatureProfile` and atomic `feature_facts` with deterministic fallback.
3. `jurisdiction_analyst.py` (`JurisdictionAnalystAgent`): Scoped strictly to one jurisdiction's retrieved sections via `BM25Retriever`.
4. `sector_specialist.py` (`SectorSpecialistAgent`): Applies taxonomy overlays for `fintech`, `health`, `edtech`, `ai`, `telecom`, and `general`.
5. `conflict_detector.py` (`ConflictDetectorAgent`): Executes deterministic `prove_conflicts_from_clauses()` + LLM nuance framing (always citation-gated).
6. `resolution_strategist.py` (`ResolutionStrategistAgent`): Proposes ranked corpus-backed technical workarounds (`strictest_common_denominator`, `regional_data_architecture`, `geo_fencing`, `consent_flow_variants`, `feature_flags`) or labels conflicts `"irreducible conflict - requires qualified legal counsel"`.
7. `verifier_critic.py` (`VerifierCriticAgent`): Enforces both `CitationVerifier` and `RightsGuard` before spec composition.
8. `report_composer.py` (`ReportComposerAgent`): Compiles versioned `CompliantArchitectureSpec` (residency zones, components, flows, Mermaid), numbered `PolicyRequirement`s (`REQ-001+`), explainable 0–100 `RiskBreakdown`, mandatory `MANDATORY_DISCLAIMER`, and JSON/Markdown exports.

### 4. Frontend Layer (`frontend/src/`)
- Next.js App Router + TypeScript `strict: true` + WCAG 2.2 AA CSS variables (light/dark themes, `prefers-reduced-motion`).
- Live Corpus Upload & Provenance (`LoadCorpusPanel`), Formal Proofs & Clause Matrix (`ConflictsList`), Versioned Spec & Mermaid/JSON Blueprint (`SpecAndArchitecturePanel`), Citation Verifier & Rights Guard Audit (`CitationAuditPanel`), and Mid-Run / Post-Run Simulated Amendment & Spec Diff (`AmendmentPanel`).
- Zero `dangerouslySetInnerHTML`; Markdown and Mermaid previews render as escaped preformatted text.
