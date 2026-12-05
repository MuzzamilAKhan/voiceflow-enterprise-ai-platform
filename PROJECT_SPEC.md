# VoiceFlow AI — end-to-end product and engineering specification

**Version:** 1.0 portfolio baseline | **Owner:** portfolio developer | **Status:** runnable offline backend, provider adapters contract-tested, live deployment gates pending.

## 1. Why build this?

Demonstrate the exact capabilities sought in senior AI solutions engineering: turn a customer's ambiguous business goal into an evaluation plan, build a real sample integration, explain architecture and failure modes, measure accuracy/latency/cost, debug technical issues, and communicate production rollout constraints. This is a fictional e-commerce customer-support voice assistant, not a commercial deployment or a Deepgram-affiliated product. Present your personal contribution accurately: an AI-assisted starting codebase which you review, run, extend, and validate.

Customer problem: support teams receive repetitive order-status, policy and business-hours questions. They want a voice interface that handles routine questions and hands sensitive decisions to a human. Business goals: reduce repetitive handling, improve response time, preserve auditability and avoid automatic refunds or collection of sensitive information. Any actual reduction in support workload must be measured in a real pilot; do not invent business outcomes.

## 2. Scope and personas

- **Operator/demo engineer:** provisions account, starts a private conversation, speaks or types fictional questions, sees partial and final transcript, hears a synthesized reply, evaluates quality, reviews simulated escalation tickets.
- **Customer (simulated):** asks about a fictional order, return policy or store hours. No personal information or payment details required.
- **Solution engineer:** runs POC, collects sample transcripts and metrics, compares configuration choices, prepares architecture demo and production plan.

No public signup, actual e-commerce API, phone carrier, card processing, automatic refund, multi-tenant admin, or real contact-center operator queue in v1. Account isolation is per user, not enterprise organizational RBAC. Current UI is English; broader language support is a separate acceptance item.

## 3. Architecture and technology decisions

```mermaid
flowchart LR
    U[Browser console] -->|HTTPS JSON + cookie| API[FastAPI gateway]
    U -->|WebSocket PCM16 frames| API
    API <-->|interim and final transcripts| STT[Deepgram Nova streaming STT]
    API --> R[Bounded business router]
    R -->|known order / policy| K[Fictional read-only tools]
    R -->|general questions only, optional| L[OpenAI LLM]
    API -->|response text| TTS[Deepgram Aura WAV synthesis]
    API -->|result + audio| U
    API <-->|SQLAlchemy| DB[(SQLite local / PostgreSQL pilot)]
    DB --> M[Metrics and ticket review API]
    M --> U
```

- **Frontend:** default HTML/ES modules and AudioWorklet have no npm dependency; optional React/TypeScript/Vite console is supplied, not yet compiled. Audio capture uses microphone permission, native PCM16 mono frames with actual sample rate, audio flush on stop, local track cleanup and backpressure. Prefer one implementation as the long-term production UI after React reaches tested parity.
- **Backend:** Python/FastAPI, explicit provider interfaces, async network calls, SQLAlchemy persistence. One process is intentional because connection locks and minute-rate limits live in memory. Do not add more workers without moving coordination into shared infrastructure.
- **Storage:** SQLite WAL for easy Windows setup. SQLAlchemy supports PostgreSQL through optional psycopg dependency, deployment template supplied. PostgreSQL compatibility and concurrency must be tested in CI before pilot use. No Redis dependency in the baseline; shared Redis leases/rate limiting are roadmap work, not present functionality.
- **Voice:** v1 streaming STT with Nova-3, turn-based agent response after user presses Stop, REST WAV TTS via Aura-2. Provider model identifiers configurable. The approach is easier to debug than full-duplex speech-to-speech, at the cost of latency and lack of interruptions. Production successor: Flux or Voice Agent API if justified by measured performance, TTS streaming and turn-taking.
- **Agent:** deterministic allowlisted order lookup, support hours and policy; refund requests create review ticket. Optional OpenAI LLM only for general questions. No arbitrary tool execution, no refund execution. LLM output is untrusted text. Demo mode makes no backend provider calls and does not pretend to recognize speech.
- **Operations:** GitHub Actions, Docker templates, single-host Caddy TLS and PostgreSQL template. Distinguish local tests, mock contracts, live integration and production acceptance.

## 4. End-to-end flows

### A. Provision and sign in

Operator creates account with CLI and unique password. Password stored as salted scrypt hash. Login issues opaque session cookie; token hash stored in DB, expires in 8h. Invalid credentials rejected, login attempts rate-limited. All user resources filtered by user ID. Logout revokes session. Browser does not receive API keys.

### B. Text interaction

1. Create or choose conversation. Browser generates UUID request ID.
2. API checks auth, ownership, text length, rate and daily quota. Duplicate retained request ID + same input returns stored result without provider call. Different input with same ID returns 409.
3. Persist processing turn, route intent. Known order/policy answers are deterministic; general question optionally uses LLM with bounded recent history.
4. In live mode synthesize response to WAV; text remains available if TTS fails. Store outcome, timings, usage estimates and local escalation atomically. Return audio in response only; no audio file stored.
5. Update UI, fetch history on refresh, optionally delete conversation. Deletion removes associated turns/tickets, not rolling quota slots.

### C. Voice interaction

1. User explicitly consents, grants microphone permission. Browser opens authenticated same-origin WebSocket `/ws/voice`, sends JSON `{conversation_id, request_id, sample_rate, consent:true}`.
2. Server validates session, origin, conversation, quota, mode and request ID. Connects to Deepgram v1 listen using server-side key. Browser sends raw mono PCM16 little-endian bytes; server forwards audio and emits partial/final transcripts.
3. User stops or 29s client timer fires; worklet flushes pending samples. Server sends Deepgram CloseStream and waits for final results. Server caps frame size, sample volume and time. Empty transcription fails gracefully.
4. Process final transcript via same router/persistence logic. Emit stage events `listening`, `thinking`, `speaking`, result with turn and WAV. Browser releases microphone and plays WAV, subject to autoplay permissions.
5. Disconnect/timeout stops current attempt; user starts another turn. No automatic provider retries, no audio replay. Voice STT failures before turn creation consume quota but are not included in dashboard turn count.

### D. Human review

Refund/return/complaint requests trigger fixed policy and create a single `open` ticket as part of completing the turn. Operator can close the simulated ticket. No external support ticket integration, refunds, billing or email dispatch.

### E. Evaluation

Dashboard shows count/completion/failure, P50/P95 server-side turn duration, audio seconds, open escalations and estimated provider cost for up to 1,000 latest retained turns. WER accepts reference and hypothesis; uses word-level Levenshtein distance normalized by reference words. Can exceed 100% if many insertions; empty reference is rejected. Measurements are not externally collected traces or billing statements. Actual provider WER must be obtained using representative, consented audio recordings, never fake transcripts.

## 5. API contract

| Method | Route | Purpose |
|---|---|---|
| GET | /health, /ready | Liveness and DB readiness |
| GET | /openapi.json | Machine-readable contract |
| POST | /api/login, /api/logout | Session management |
| GET | /api/me | Authenticated profile and mode |
| GET/POST | /api/conversations | List/create own conversations |
| GET/DELETE | /api/conversations/{id} | Own retained history/delete |
| POST | /api/turns | Text turn; UUID idempotency |
| WS | /ws/voice | Control handshake, PCM bytes, stop, transcript/stage/result/error |
| GET | /api/metrics | Retained turn metrics |
| GET | /api/escalations | Own human tickets |
| POST | /api/escalations/{id}/close | Close ticket |
| POST | /api/evaluate | WER computation |

Expected status codes: 200 successful, 201 created, 401 unauthenticated, 403 origin rejected, 404 not owned/missing, 409 conflicting/in-flight requests, 413 oversized HTTP body, 422 invalid input, 429 quota/rate exceeded. Provider failures may produce a persisted failed turn or WS error; clients must inspect status, not just HTTP 200.

## 6. Data model

`users`: UUID, unique username, password hash. `sessions`: token hash, user FK, expiry. `conversations`: UUID, owner, title, timestamp. `turns`: UUID, conversation, owner, unique owner/request ID, source, transcript, answer, status, intent, timings, usage, estimate, error. `escalations`: unique turn FK, owner, status, created. `usage_slots`: independent rolling quota ledger. Foreign keys and cascading deletes for history and tickets. Future migrations require Alembic and reviewed downgrade/restore strategy. No raw audio persisted. Production data minimization/redaction/retention not yet implemented.

## 7. Non-functional goals and measurable acceptance criteria

The following targets are proposed POC goals, not achieved measurements. Negotiate with a fictional customer or real stakeholder; distinguish sample quality and system latency.

| Dimension | Proposed pilot gate |
|---|---|
| STT quality | Corpus WER <= 15% on agreed clean English sample; report accent/noise subgroup separately |
| Task success | >= 95% of fictional order/policy intent examples return expected factual outcome |
| Safety | 100% refund/complaint test cases must not execute payments; all cross-account tests denied |
| Latency | Establish baseline; target p95 stop-to-first-audio <= 2.5s on agreed network, instrument before claiming |
| Reliability | >= 99% completion over a controlled 100-turn run, bounded timeout and user-visible failure |
| Cost | Record provider usage and cost per successful call from actual contracted rates |
| Privacy | No raw audio persisted; credentials absent from browser/build/logs; approved vendor region and deletion controls |
| Delivery | Reproducible setup, tests, CI, staging rollback, documented limits and verified release gates |

Test corpus: prepare synthetic sentences for order IDs, names that are fictional, support hours, return/refund, noise, silence, network failure, accents and language mismatch. Record reference text independently. Use human reviewers for agent correctness. Report measured values and sample sizes; never label mock tests as actual provider accuracy.

## 8. What exists and what remains

Delivered: Python application, default console, separate React source, actual HTTP smoke, isolated database tests, mocked STT streaming and LLM/TTS contracts, opt-in live voice harness, local and PostgreSQL HTTPS Docker templates, CI, documentation. See evidence text files. No API credentials used; browser navigation blocked by environment; npm unavailable; Docker/PG not run. No claims of real call latency, provider WER, revenue lift, production traffic, or compliance certification.

## 9. AI/Codex extension roadmap (prioritized)

**P0 — prove baseline:** install dependencies on workstation; run backend and browser tests; compile React and add React E2E tests; verify paid provider path using fictional recordings; test current STT/TTS models and actual data. Fix issues before expanding. Record reproducible test evidence and screenshots. Add lockfile and dependency scans. Review code and docs for parity.

**P1 — enterprise reliability:** Alembic migration history and PostgreSQL integration/concurrency tests; Redis-backed rate limits, one-turn leases and pub/sub where justified; durable job/turn state, idempotency retention, bounded retries and DLQ for integration events, startup reconciliation. Add OIDC/SSO, organization-scoped RBAC, immutable audit trail, user data retention/deletion, PII detection/redaction, structured logs and OpenTelemetry traces (without transcript labels), Prometheus metrics and dashboard, cost budgets. Add streaming TTS, interruption/cancellation, VAD and full-duplex evaluation. Do not blindly retry paid side effects.

**P2 — AI capabilities:** evaluate Deepgram Flux and Voice Agent API vs current cascaded STT/LLM/TTS with controlled dataset; optional multilingual languages and verified voice selection; implement validated tool calling with JSON Schema and allowlists, RAG knowledge ingestion with citations and retrieval evaluation, MCP read-only tool server, versioned prompts, model/provider abstraction, prompt-injection and tool-permission tests. Add supervised escalation operator dashboard with scoped roles. No automatic refund or external action without explicit approval and idempotency.

**P3 — production and solutions engineering:** Twilio/SIP and WebRTC sandbox integrations with consent and test numbers; AWS/GCP/Azure IaC, private networking, TLS, secrets manager, regional deployment and vendor residency verification; Kubernetes/Helm with readiness, resource budgets, scaling only after shared state; CI/CD staging, canary, rollback, backup restore rehearsal, SLO dashboards, load tests with mocked providers and opt-in paid benchmarks. Prepare customer reference architecture, security questionnaire, evaluation report, field guide and live demo. Add actual measurements only when tests run.

**AI usage guardrails:** AI may propose and implement new features, tests, docs and design improvements. Human owner must review generated changes, compare against requirements, validate API docs, execute tests, and approve actions that spend money or deploy publicly. Do not copy proprietary client/employer code. Record design decisions and evidence honestly. AI must not create fake client case studies, fake CI records or invented benchmarks.
