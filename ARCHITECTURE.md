# LexForge Architecture

## System Overview
LexForge is a modular, multi-agent legal engineering system designed to analyze proposed product features against cross-jurisdictional regulations and sector overlays without heavyweight framework lock-in.

```mermaid
flowchart TD
    UI["Next.js App Router UI (localhost:3000)"] -->|"POST /api/analyze/stream (SSE)"| API["FastAPI Security & Rate-Limit Layer (localhost:8000)"]
    API --> ORCH["1. Orchestrator Agent"]
    ORCH -->|"SHA-256 Cache Hit?"| CACHE["LRU Cache (feature, jurisdictions, sector)"]
    ORCH -->|"Delimited Untrusted Input"| FP["2. Feature Profiler Agent"]
    FP -->|"FeatureProfile"| PARALLEL["asyncio.gather + per-agent timeout"]
    PARALLEL --> JA1["3a. Jurisdiction Analyst [EU]"]
    PARALLEL --> JA2["3b. Jurisdiction Analyst [US]"]
    PARALLEL --> JA3["3c. Jurisdiction Analyst [IN]"]
    PARALLEL --> JA4["3d. Jurisdiction Analyst [UK]"]
    PARALLEL --> JA5["3e. Jurisdiction Analyst [CN]"]
    PARALLEL --> SS["4. Sector Specialist Agent"]
    JA1 & JA2 & JA3 & JA4 & JA5 -->|"Scoped Tag + BM25"| CORPUS[("JSON Corpus: data/regulations/*.json")]
    SS --> CORPUS
    PARALLEL --> CD["5. Conflict Detector (Rules Engine + LLM)"]
    CD --> RS["6. Resolution Strategist (6 Archetypes)"]
    RS --> VC["7. Verifier / Critic (Citation & Confidence Gate)"]
    VC --> RC["8. Report Composer (Risk Breakdown + JSON/MD)"]
    RC -->|"SSE trace + report events"| UI
```

## Component Boundaries

### 1. Knowledge Layer (`backend/app/knowledge/`)
- `loader.py`: Config-driven ingestion from `backend/data/jurisdictions.json` and `backend/data/regulations/*.json`. Adding a jurisdiction requires only a JSON config entry and data file.
- `retrieval.py`: Hybrid tag-filter + pure-Python Okapi BM25 scorer. No external vector DB required.
- `rules_engine.py`: Deterministic extractor and rules engine encoding the 5 core conflict patterns:
  1. Erasure rights vs. financial/AML 5-year retention (`RULE-ERASURE-VS-RETENTION`)
  2. Divergent breach-notification windows (`RULE-BREACH-WINDOWS`: CERT-In 6h vs. GDPR/UK 72h)
  3. Data localization vs. cross-border transfers (`RULE-LOCALIZATION-VS-TRANSFER`)
  4. Age-of-consent differences (`RULE-AGE-OF-CONSENT`: 13/14/16/18 floors)
  5. AI & emotion-recognition restrictions (`RULE-AI-EMOTION-RESTRICTIONS`: EU AI Act vs. permissive regions)

### 2. LLM Layer (`backend/app/llm/`)
- `base.py`: `LLMProvider` abstraction, `<UNTRUSTED_FEATURE_DESCRIPTION>` delimiter escaping, `ANTI_INJECTION_DIRECTIVE`, and `TokenBudgetTracker`.
- `mock_provider.py`: Offline zero-network deterministic provider driven by the rules engine (default when `GEMINI_API_KEY` is blank).
- `gemini_provider.py`: Server-side Gemini REST client with strict Pydantic validation, exponential backoff retries, timeouts, and token accounting.
- `cache.py`: Thread/async-safe bounded LRU cache keyed by SHA-256 of canonicalized `(feature, sorted(jurisdictions), sector, provider_mode)`.

### 3. Multi-Agent Layer (`backend/app/agents/`)
1. `orchestrator.py` (`LexForgeOrchestrator`): Plans execution, checks cache, runs analysts & sector specialist concurrently via `asyncio.gather` with `asyncio.wait_for`, emits real-time SSE events.
2. `feature_profiler.py` (`FeatureProfilerAgent`): Extracts `FeatureProfile` from untrusted prose with deterministic fallback.
3. `jurisdiction_analyst.py` (`JurisdictionAnalystAgent`): Scoped strictly to one jurisdiction's retrieved provisions.
4. `sector_specialist.py` (`SectorSpecialistAgent`): Applies overlays for `fintech`, `health`, `edtech`, `ai`, `telecom`, and `general`.
5. `conflict_detector.py` (`ConflictDetectorAgent`): Pairwise conflict classification (`direct_contradiction`, `stricter_overlap`, `ambiguity_gap`).
6. `resolution_strategist.py` (`ResolutionStrategistAgent`): Proposes and ranks strategies across `geo_fencing`, `strictest_common_denominator`, `regional_data_architecture`, `consent_flow_variants`, `feature_flags`, and `contractual_mechanisms`.
7. `verifier_critic.py` (`VerifierCriticAgent`): Drops claims without valid corpus citations, lowers confidence on unverified provisions (`<= 0.72`), and sets `needs_human_legal_review = True`.
8. `report_composer.py` (`ReportComposerAgent`): Computes explainable 0–100 `RiskBreakdown`, attaches the mandatory informational/non-legal-advice disclaimer, and renders JSON & Markdown exports.

### 4. Frontend Layer (`frontend/src/`)
- Next.js App Router + strict TypeScript + accessible CSS variables supporting light/dark themes and `prefers-reduced-motion`.
- Code-split secondary panels (`AgentTracePanel`, `RiskBreakdownPanel`, `ReportExportBar`) via `next/dynamic` and memoized table/accordion views.
- Zero `dangerouslySetInnerHTML`; Markdown preview renders as escaped preformatted text.
