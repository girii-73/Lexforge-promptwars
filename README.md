# LexForge — Cross-Jurisdictional Regulatory Conflict Resolver

> **Informational engineering tool — NOT legal advice.** LexForge maps proposed product features against seeded statutory provisions across global regions and industry sectors, surfacing direct contradictions, stricter overlaps, ambiguity gaps, and engineering mitigations. Low-confidence or unverified citations are explicitly flagged as **"Needs human legal review"**.

## Architecture

```mermaid
flowchart LR
    User["Product / Legal Engineer"] --> UI["Next.js App Router UI (:3000)"]
    UI -->|"POST /api/analyze/stream (SSE)"| API["FastAPI + Security Middleware (:8000)"]
    API --> ORCH["Orchestrator Agent"]
    ORCH --> CACHE["SHA-256 LRU Cache"]
    ORCH --> FP["Feature Profiler"]
    FP --> PAR["Parallel Gather (asyncio)"]
    PAR --> EU["Analyst: EU"]
    PAR --> US["Analyst: US/CA"]
    PAR --> IN["Analyst: IN"]
    PAR --> UK["Analyst: UK"]
    PAR --> CN["Analyst: CN"]
    PAR --> SEC["Sector Specialist"]
    EU & US & IN & UK & CN & SEC -->|"Tag + BM25"| KB[("JSON Corpus: data/regulations/*.json")]
    PAR --> CD["Conflict Detector (Rules + LLM)"]
    CD --> RS["Resolution Strategist"]
    RS --> VC["Verifier / Critic"]
    VC --> RC["Report Composer"]
    RC -->|"JSON + Markdown + Risk Score"| UI
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for module boundaries and [PROBLEM_ALIGNMENT.md](PROBLEM_ALIGNMENT.md) for full traceability to the problem statement.

## Quickstart

### Prerequisites
- Python 3.11+ (tested on 3.11.9; compatible with 3.12)
- Node.js 24+ and npm 11+

### Setup & Install
1. Copy `.env.example` to `.env` (leave `GEMINI_API_KEY=` blank to run offline via `MockProvider`, or supply a server-side key to enable `GeminiProvider`):
   ```bash
   cp .env.example .env
   ```
2. Create the Python virtual environment and install pinned dependencies:
   ```bash
   python -m venv backend/.venv
   # Windows: backend\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
   # POSIX:   backend/.venv/bin/python -m pip install -r backend/requirements-dev.txt
   ```
3. Install frontend dependencies and Playwright Chromium:
   ```bash
   npm --prefix frontend install
   npx --prefix frontend playwright install chromium
   ```

### Single-Command Run & Test
- **Start both Backend (`http://localhost:8000`, Swagger `/docs`) and Frontend (`http://localhost:3000`) with one command:**
  ```bash
  npm run dev
  ```
- **Run all checks, linters, typecheckers, unit/integration tests, coverage, benchmarks, and Playwright + Axe E2E tests in one command:**
  ```bash
  npm test
  ```

## How LexForge Meets All Six Acceptance Criteria

1. **Code Quality**: Strict typing (`mypy --strict` across 29 backend files, TypeScript `strict: true`), `ruff check` + `ruff format`, `eslint` + `prettier` passing with zero errors, small single-purpose agent/knowledge modules, and conventional commits.
2. **Security**: Untrusted input max-length enforcement and `<UNTRUSTED_FEATURE_DESCRIPTION>` prompt delimiting, `ANTI_INJECTION_DIRECTIVE`, strict Pydantic validation on every endpoint and LLM output, per-IP sliding-window rate limiting (`429`), locked `CORS_ORIGINS`, CSP + defensive security headers on both FastAPI and Next.js, zero `dangerouslySetInnerHTML`, no user-input logging by default (`LOG_USER_INPUT=false`), pinned dependencies with 0 vulnerabilities in `pip-audit` and `npm audit` (documented in [SECURITY.md](SECURITY.md)).
3. **Efficiency**: Concurrent jurisdiction analysts and sector specialist via `asyncio.gather` with per-agent timeouts (`asyncio.wait_for`), deterministic rules-engine pre-filtering, pure-Python top-k tag + BM25 retrieval, SHA-256 LRU cache, SSE live streaming, `next/dynamic` code-splitting + `React.memo`/`useMemo`, and a 5-jurisdiction mock benchmark verified well under 10s.
4. **Testing**: `pytest` + `pytest-asyncio` + `httpx` covering every agent, retrieval, rules engine, Gemini mock transport, prompt-injection cases, rate limiting, and benchmark (>90% backend coverage); `vitest` + React Testing Library + `jest-axe`; and full-flow Playwright E2E + `@axe-core/playwright`. Everything executes via `npm test`.
5. **Accessibility (WCAG 2.2 AA)**: Semantic landmarks (`header`, `nav`, `main`, `footer`), skip-to-main link, labelled form controls and fieldsets, `<th scope="col|row">` + `<caption>` obligation matrix, `aria-live="polite"` agent progress, icon + text severity/verification badges (never color alone), >= 4.5:1 light/dark contrast, `prefers-reduced-motion` support, and zero Axe violations across unit and E2E tests.
6. **Problem Statement Alignment**: Traceability table in [PROBLEM_ALIGNMENT.md](PROBLEM_ALIGNMENT.md) maps every phrase of the problem statement to implemented capabilities, files, and tests, preloaded with the multi-jurisdictional AI voice support & emotion Demo Scenario.
