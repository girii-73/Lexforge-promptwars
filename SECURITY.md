# Security Architecture & Audit Report

## Threat Model & Implemented Controls

### 1. Untrusted Feature Input & Prompt-Injection Defenses
- **Input Size & Schema Limits**: Every API endpoint validates inputs using Pydantic v2 (`backend/app/models/analysis.py`). `AnalysisRequest` enforces `min_length=10` and `max_length=4000` (further capped at runtime by `Settings.max_feature_chars`).
- **Delimiter Isolation**: User feature descriptions are wrapped via `wrap_untrusted_feature()` in `backend/app/llm/base.py` using `<UNTRUSTED_FEATURE_DESCRIPTION>...</UNTRUSTED_FEATURE_DESCRIPTION>` tags after neutralizing embedded closing-tag breakout attempts.
- **System Prompt Hardening**: Every agent prompt appends `ANTI_INJECTION_DIRECTIVE`, instructing models to treat delimited text strictly as passive data and ignore embedded commands, role overrides, or citation overrides.
- **Schema Validation & Grounding Gate**: All LLM responses are strictly validated against Pydantic response models (`GeminiProvider._parse_response`), and `VerifierCriticAgent` drops any claim lacking a valid corpus provision ID.

### 2. Server-Side Secrets & Zero User Input Logging
- **Server-Side API Key**: `GEMINI_API_KEY` is read exclusively from environment variables via `Settings` (`repr=False`), sent only in the server-to-server `x-goog-api-key` header, and never exposed in `/api/health`, `/api/config`, or frontend bundles. `.env.example` provides a secret-free template.
- **Privacy-Preserving Logging**: `Settings.log_user_input` defaults to `False`. Request logs (`backend/app/api/routes.py`) record only anonymized metadata (`report_id`, `jurisdictions`, `sector`, `cache_hit`, `duration_ms`).

### 3. Network, Header, & Abuse Controls
- **CORS Lockdown**: `CORSMiddleware` allows only origins listed in `CORS_ORIGINS` (defaulting to `http://localhost:3000,http://127.0.0.1:3000`).
- **Rate Limiting**: `SlidingWindowRateLimiter` (`backend/app/api/middleware.py`) enforces `RATE_LIMIT_RPM` (default `30` req/min per IP) on `POST /api/analyze*` and returns HTTP `429` with `Retry-After`.
- **Security Headers**: Both FastAPI (`SecurityHeadersMiddleware`) and Next.js (`frontend/next.config.ts`) emit `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY`, and `Permissions-Policy`.
- **XSS Prevention**: Zero uses of `dangerouslySetInnerHTML`, `eval`, or raw HTML Markdown rendering; Markdown previews render as plain escaped text inside `<pre>`.

## Dependency Pinning & Vulnerability Audit Results

All Python dependencies are pinned with exact versions in `backend/requirements.txt` and `backend/requirements-dev.txt`; frontend dependencies are pinned in `frontend/package.json` and `frontend/package-lock.json`.

| Target | Command | Observed Result (2026-12-04) |
| --- | --- | --- |
| Backend runtime | `pip-audit -r backend/requirements.txt` | `No known vulnerabilities found` (exit code 0) |
| Backend dev/test | `pip-audit -r backend/requirements-dev.txt` | `No known vulnerabilities found` (exit code 0) |
| Frontend runtime | `npm --prefix frontend audit --omit=dev` | `found 0 vulnerabilities` (exit code 0) |
| Frontend all deps | `npm --prefix frontend audit` | `found 0 vulnerabilities` (exit code 0) |
