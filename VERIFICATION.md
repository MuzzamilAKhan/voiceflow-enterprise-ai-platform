# VoiceFlow AI — Verification & Test Evidence

> **Status:** Verified local application baseline with live Deepgram STT and TTS provider usage observed. Full production readiness has not yet been established.
>
> **Last updated:** December 7, 2026 (Pakistan local time).

## 1. Scope

This document records reproducible test results, manual application observations, provider usage evidence, known limitations, and remaining validation tasks for VoiceFlow AI. It distinguishes automated tests, manual observations, and external provider billing evidence from future implementation plans.

VoiceFlow AI is an independently maintained, AI-assisted enterprise portfolio implementation for a fictional customer-support environment. It is not affiliated with Deepgram and does not represent a commercial production deployment.

## 2. Development Environment

| Component | Version / Configuration |
|---|---|
| Operating system | Microsoft Windows |
| Python | 3.13.7 |
| Node.js | 24.5.0 |
| npm | 11.5.1 |
| Backend | FastAPI / Uvicorn |
| Frontend | React / TypeScript |
| Build tool | Vite 6.4.6 |
| Database | SQLite / SQLAlchemy |
| Test framework | pytest 9.0.2 |
| Local application | http://127.0.0.1:8000/react/ |
| Baseline branch | `main` |
| Live verification branch | `feature/deepgram-live-voice` |

## 3. Local Baseline — December 5, 2026

| Verification | Result |
|---|---|
| Python dependency installation | Passed |
| Automated backend tests | 12/12 passed |
| Backend test execution time | 4.68 seconds |
| npm dependency installation | Passed |
| npm audit at installation | 0 reported vulnerabilities |
| TypeScript compilation | Passed |
| React production build | Passed |
| Vite build time | 905 ms |
| JavaScript bundle size | 235.78 KB |
| Gzip JavaScript bundle size | 73.63 KB |
| User authentication | Passed |
| Conversation creation and retrieval | Passed |
| Conversation persistence | Passed |
| Fictional order tracking | Passed |
| Refund escalation response | Passed |
| Evaluation API | HTTP 200 observed |
| React dashboard rendering | Passed |

### Baseline screenshot

![VoiceFlow AI offline console](docs/screenshots/voice-console.png)

## 4. Live Deepgram Verification — December 7, 2026

### Provider configuration

| Component | Configuration |
|---|---|
| Application mode | Live |
| Speech-to-text (STT) | Deepgram Nova-3 streaming |
| Text-to-speech (TTS) | Deepgram Aura-2 (`aura-2-thalia-en` configured model) |
| Agent intelligence | Deterministic business logic |
| OpenAI integration | Disabled for this verification phase |
| Ollama integration | Not yet implemented |
| Audio interaction | Streaming transcription, turn-based response |

### Regression test results

- **12 passed, 1 warning in 5.19 seconds.**
- No failed automated tests in this run.
- The provider contract tests use mocks; they do not themselves exercise live paid services.

| Automated test | Result |
|---|---|
| `test_auth_and_isolation` | Passed |
| `test_order_and_history` | Passed |
| `test_escalation_and_idempotency` | Passed |
| `test_wer` | Passed |
| `test_csrf_and_size` | Passed |
| `test_quota_survives_deletion` | Passed |
| `test_websocket_auth_and_demo` | Passed |
| `test_voice_protocol_with_mock_provider` | Passed |
| `test_tts_failure_preserves_text_and_ticket` | Passed |
| `test_deepgram_stream_adapter[normal]` | Passed |
| `test_deepgram_stream_adapter[invalid_frame]` | Passed |
| `test_http_provider_contract` | Passed |

### Manual application observations

| Verification | Result |
|---|---|
| FastAPI server startup | Passed |
| React frontend and assets | HTTP 200 observed |
| User authentication | Passed |
| Live provider indicator | `LIVE PROVIDERS` displayed |
| Microphone consent and controls | Available; consent selected |
| Support-hours question | Displayed correctly |
| Agent response | Correct fictional support hours |
| Generated audio | Audio player displayed approximately 4 seconds |
| Observed turn-duration metric | 8,455 ms (single observed turn) |
| Live Nova-3 streaming usage | Confirmed at provider billing level |
| Live Aura-2 synthesis usage | Confirmed at provider billing level |
| Microphone transcription accuracy and audible playback | Formal manual confirmation / repeatable evidence pending |

Example observed interaction:

```text
User: What are your support hours?
Agent: The fictional support desk is open Monday to Friday, 9 AM to 5 PM.
```

The displayed 8,455 ms value is an application-reported turn-duration metric, not an independently measured STT latency, TTS latency, or time to first audible audio. The audio player shows generated media duration; it is not a response-latency measurement. Provider billing confirms real service usage, but does not independently establish the accuracy or playback quality of a specific microphone session.

### Live screenshots

<!-- Add these image links after saving the corresponding screenshots in docs/screenshots/. -->
<!-- ![Live provider console](docs/screenshots/live-voice-console.png) -->
<!-- ![Live voice response](docs/screenshots/live-voice-response.png) -->

## 5. Deepgram Billing & Cost Verification

The Deepgram Billing Overview initially displayed **$200.00** in available credits on the Pay As You Go plan, with auto-reload turned off. The subsequent Billing Spend screenshot reported **$0.00238** total spend for the displayed November 29–December 6, 2026 date range (provider console date range).

| Billing observation | Value |
|---|---|
| Initial available credits | $200.00 |
| Plan | Pay As You Go |
| Auto-reload | Off at the time of verification |
| Total reported provider spend | $0.00238 USD |
| Aura-2 (Pre-recorded) share | 83% (rounded chart share) |
| Nova-3 (Stream) share | 17% (rounded chart share) |
| Estimated remaining credit | $199.99762, assuming no other debits or adjustments |
| Initial credits consumed | Approximately 0.00119% |
| Payment method / out-of-pocket charge | Not independently verified |

Approximate cost allocation derived from the rounded chart shares:

| Service | Estimated spend (USD) |
|---|---:|
| Aura-2 TTS | $0.0019754 |
| Nova-3 streaming STT | $0.0004046 |
| Total reported spend | $0.00238 |

These allocations are estimates, not exact provider line items. The spend view covers the project and selected date range; it is not an isolated per-turn invoice. The remaining credit is calculated, not a new observed balance. Provider usage consumes credits even when no money is paid out of pocket.

### Cost controls

- Keep auto-reload disabled and do not add a payment method or purchase credits for the zero-out-of-pocket development phase.
- Check Billing Overview, Spend, and Payment info before extended testing.
- Keep OpenAI disabled until explicitly required and approved.
- Use application turn quotas as a usage-control measure, not a provider-level hard spending cap.
- Stop cloud-provider testing before available credits are exhausted.
- Implement local STT, LLM, and TTS providers to remove ongoing dependence on external API credits.

<!-- Optional: add a redacted billing screenshot here after removing account email, project ID, and any sensitive details. -->
<!-- ![Deepgram billing evidence](docs/screenshots/deepgram-billing-spend.png) -->

## 6. Security & Repository Verification

| Check | Result |
|---|---|
| Feature branch | `feature/deepgram-live-voice` |
| Working tree at test time | Clean |
| Local branch tracking | Up to date with its remote tracking branch |
| `.env` ignored | Confirmed with `git check-ignore -v .env` |
| `.env` tracked by Git | No output from `git ls-files -- .env` |
| Previously exposed development key | Revocation / replacement must be confirmed |
| Production security audit | Pending |

API keys must remain in the local `.env` file or an approved secret manager. Never publish API secrets, real customer data, or raw unredacted billing screenshots. A Git ignore check does not establish that a previously exposed key was revoked or that no secrets exist elsewhere in repository history.

## 7. Reproduce the Verification

From the repository root in Windows CMD:

```cmd
.venv\Scripts\activate.bat
python -m pytest -v
python tests/http_smoke.py
node --check web/app.js
node --check web/pcm-worklet.js
```

Run the HTTP smoke test on an available local port as documented by the test script; stop any conflicting server first.

Build the React console:

```cmd
cd frontend
npm ci
npm run build
cd ..
```

Start the application:

```cmd
python -m uvicorn app:app --host 127.0.0.1 --port 8000 --ws-max-size 65536
```

Open `http://127.0.0.1:8000/react/`. Use demo mode for routine offline testing. Enable live mode only after confirming credentials and billing controls. Keep test inputs fictional. Live calls can consume provider credits.

### Remaining manual live checks

- [ ] Speak the support-hours question, confirm the transcript and listen to the complete generated response.
- [ ] Speak an order-tracking request for fictional order `VF-1001`.
- [ ] Speak a request for an unknown order, such as `VF-9999`.
- [ ] Request a refund and verify a human-review ticket is created; no automatic refund occurs.
- [ ] Test silence, denied microphone permission and provider failure handling.
- [ ] Confirm conversation persistence after refreshing the browser.
- [ ] Capture redacted logs, screenshots and provider usage evidence for repeated tests.
- [ ] Collect reference/hypothesis transcripts for WER and separate latency measurements.

## 8. Known Issues and Limitations

| Item | Status / Impact |
|---|---|
| Starlette/AnyIO `BlockingPortal` deprecation warning | Non-blocking; tests passed |
| Missing favicon | HTTP 404; cosmetic |
| Malformed `/react/**` URL on Windows | Previously returned HTTP 500; hardening pending |
| `/react` redirect | HTTP 307 to `/react/`; expected |
| Initial unauthenticated `/api/me` | HTTP 401 before login; expected |
| Conversation intelligence | Deterministic rules; no active generative LLM |
| Full-duplex voice / barge-in | Not implemented |
| Live provider accuracy and latency benchmarks | Pending |
| Automated browser and microphone testing | Pending |
| PostgreSQL and Docker deployment validation | Pending |
| GitHub Actions execution | Not independently verified in this record |
| Cloud deployment, production load testing and security audit | Pending |

## 9. Next Phase — Ollama Local LLM Integration

The next milestone is to introduce a local LLM adapter without paid OpenAI requests, while preserving the working Deepgram speech pipeline and deterministic business rules.

- [ ] Install and verify Ollama on the development machine.
- [ ] Download and benchmark a suitable lightweight local model (initial candidate: `qwen3:1.7b`).
- [ ] Verify the local Ollama REST API.
- [ ] Implement configurable LLM provider selection and bounded conversation context.
- [ ] Preserve authoritative order lookup and human approval for refunds.
- [ ] Implement timeout handling, safe fallback, and local-only provider controls.
- [ ] Add automated provider and regression tests.
- [ ] Record actual latency, model output and token metrics.
- [ ] Update the React UI, README and this verification record.
- [ ] Later: introduce local STT and TTS, RAG, MCP, agent orchestration, and enterprise infrastructure.

These are planned enhancements, not completed features. Fully local voice processing will require local STT and TTS in addition to Ollama.

## 10. Evidence & Supporting Documentation

- [Project README](README.md)
- [Project specification](PROJECT_SPEC.md)
- [Codex implementation handoff](CODEX_PROMPT.md)
- [Deployment guide](docs/DEPLOYMENT.md)
- [Security guide](docs/SECURITY.md)
- [POC and evaluation guide](docs/POC_GUIDE.md)
- [Original automated test results](test-results.txt)
- [Original HTTP smoke test results](http-test-results.txt)
- [Original browser test status](browser-test-results.txt)

The original result files describe the initial build environment; subsequent Windows verification results are recorded separately above.

## 11. Verification Summary

The local application baseline, React build, regression tests, live provider activation, and actual Deepgram STT/TTS usage have supporting evidence. The first observed live support-hours response and generated audio are documented. Formal repeated voice-quality validation, local LLM integration, infrastructure testing, and production hardening remain pending. No commercial production benchmarks or guaranteed zero-cost cloud operation are claimed.
