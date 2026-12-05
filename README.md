# VoiceFlow AI

**Enterprise Conversational Voice AI · Solutions Engineering Portfolio**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-Frontend-087EA4?logo=react&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Tests](https://img.shields.io/badge/Local_tests-12%2F12_passed-238636)
![Status](https://img.shields.io/badge/Status-Verified_local_baseline-blue)

VoiceFlow AI is a full-stack, AI-assisted portfolio project demonstrating how a conversational voice solution can support enterprise customer-service workflows. It combines browser audio streaming, speech recognition and synthesis adapters, bounded agent routing, persistent conversations, human escalation, and measurable evaluation in a fictional e-commerce environment.

The goal is to demonstrate practical engineering judgment: reliable integrations, secure API boundaries, real-time communication, responsible automation, and evidence-based technical evaluation.

> **Project status:** The offline application, React production build, and automated backend tests have been verified locally. Live Deepgram/OpenAI services, automated browser tests, and production infrastructure still require validation. This is an independent portfolio project, not a commercial deployment or an official Deepgram product.

## Application preview

![VoiceFlow AI React voice console](docs/screenshots/voice-console.png)

*Actual local React dashboard in offline demo mode, showing fictional order tracking, conversation history and refund escalation responses.*

## Key capabilities

| Capability | Implementation |
| --- | --- |
| Conversational interface | React/TypeScript console and dependency-free HTML/JavaScript alternative |
| Real-time speech recognition | Browser PCM16 audio over WebSockets, Deepgram STT adapter with interim and final transcripts |
| Speech synthesis | Deepgram TTS adapter and optional browser speech synthesis in the default demo UI |
| AI integration | Optional OpenAI API for general support responses; bounded conversation context |
| Business workflows | Deterministic fictional order lookup, support hours and refund-policy handling |
| Human-in-the-loop | Persisted escalation tickets; sensitive financial actions are not executed |
| Conversation management | Persistent history, conversation deletion and request idempotency |
| Evaluation | Word error rate (WER), P50/P95 processing latency and configurable usage-cost estimates |
| Security | Session authentication, per-user isolation, origin validation, quotas and bounded audio frames |
| Delivery | Docker and PostgreSQL deployment templates, GitHub Actions, tests and operational documentation |

## Architecture

```mermaid
flowchart TD
    UI[React / TypeScript console] -->|REST API and WebSocket| API[FastAPI application]
    MIC[Browser microphone / AudioWorklet] -->|PCM16 audio| API
    API -->|Streaming audio| STT[Deepgram STT adapter]
    STT -->|Interim and final transcripts| API
    API --> ROUTER[Deterministic intent router]
    ROUTER --> TOOLS[Fictional order and policy lookup]
    ROUTER --> REVIEW[Human escalation]
    ROUTER -->|Optional general replies| LLM[OpenAI adapter]
    TOOLS --> API
    REVIEW --> DB[(SQLAlchemy / SQLite)]
    LLM --> API
    API -->|Response text| TTS[Deepgram TTS adapter]
    TTS -->|WAV audio| API
    API -->|Text and audio| UI
    API --> DB
    API --> EVAL[Evaluation and metrics]
    EVAL --> UI
```

The diagram shows the implemented logical architecture, including provider adapters whose external connections remain unverified. PostgreSQL is available as a deployment option, not the verified local database.

### Engineering decisions

- **Separate provider adapters from application logic:** external speech and LLM services can be tested with mocks without requiring paid calls.
- **Keep sensitive decisions deterministic:** known order facts and refund escalation are handled by application rules, not by unrestricted model actions.
- **Persist business state independently of audio playback:** a TTS failure can preserve the text response and escalation record.
- **Use bounded, turn-based voice interaction:** streaming transcription is supported, but responses are generated after the user stops speaking. Full-duplex speech and interruption handling are future work.
- **Start with a single-instance architecture:** SQLite and one application worker keep the demo reproducible. Distributed quotas, locks and database migrations are needed before horizontal scaling.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Backend | Python, FastAPI, Pydantic, AsyncIO, HTTPX |
| Frontend | React, TypeScript, Vite, HTML, CSS, JavaScript |
| Audio and transport | Web Audio API, AudioWorklet, PCM16, WebSockets |
| Voice and AI | Deepgram Nova-3 and Aura-2 configuration, optional OpenAI integration |
| Persistence | SQLAlchemy, SQLite; PostgreSQL deployment option |
| Testing | Pytest, HTTP smoke tests, Playwright browser harness, opt-in live voice harness |
| Infrastructure | Docker, Docker Compose, Caddy HTTPS template, GitHub Actions |

## Getting started

### 1. Prerequisites

- Python 3.13 (verified locally with 3.13.7)
- Git
- Node.js 22+ and npm for the React console (verified with Node.js 24.5.0 and npm 11.5.1)
- A modern browser; microphone permission for live voice mode

No provider credentials are required for the text-based offline demo.

### 2. Clone and configure (Windows CMD)

```cmd
git clone https://github.com/MuzzamilAKhan/voiceflow-enterprise-ai-platform.git
cd voiceflow-enterprise-ai-platform
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements-dev.txt
copy .env.example .env
python manage.py create-user admin
python -m pytest -q
```

Use a unique password of at least 12 characters. Password input is intentionally hidden. Create the account once; do not recreate it on every restart. If `.env` already exists, keep it rather than overwriting it. For macOS/Linux, use `source .venv/bin/activate` and `cp .env.example .env` for the corresponding setup steps.

### 3. Build the React frontend

From the repository root, with the virtual environment active:

```cmd
cd frontend
npm ci
npm run build
cd ..
```

The committed `package-lock.json` supports reproducible dependency installation. To run the default HTML/JavaScript console instead, skip this build step.

### 4. Start the application

```cmd
python -m uvicorn app:app --host 127.0.0.1 --port 8000 --ws-max-size 65536
```

| Interface | URL |
| --- | --- |
| React console | http://127.0.0.1:8000/react/ |
| Default console | http://127.0.0.1:8000/ |
| Liveness | http://127.0.0.1:8000/health |
| Database readiness | http://127.0.0.1:8000/ready |
| OpenAPI contract | http://127.0.0.1:8000/openapi.json |

Sign in as `admin` using the password you created. Restart Uvicorn after building React or editing `.env`. If port 8000 is occupied, use port 8004 and set `APP_ORIGIN=http://127.0.0.1:8004` in `.env`. Keep the same hostname and port throughout. Interactive Swagger UI is intentionally disabled under the application's content security policy.

For frontend development with Vite HMR, run `npm run dev` from `frontend/`, set backend `APP_ORIGIN=http://127.0.0.1:5173`, and restart the backend on port 8000.

## Demo walkthrough

1. Create a conversation and ask **Where is order VF-1001?** The fictional order is shipped, with estimated delivery in 2–3 business days.
2. Ask **I want a refund for my order.** The application explains the fictional policy and creates a human-review ticket instead of issuing a refund.
3. Open **Human review**, inspect the ticket and close it if appropriate.
4. Refresh the page and reopen the conversation to verify persisted history.
5. Open **Evaluation & metrics** and compare a reference transcript with a hypothesis transcript to calculate WER.

The offline mode uses deterministic business rules, not live LLM inference or Deepgram microphone processing. Optional browser speech synthesis may use external services depending on the operating system and voice; leave it disabled for strictly offline testing.

## Live voice configuration

Obtain a Deepgram key from the [developer console](https://console.deepgram.com/). An [OpenAI API key](https://platform.openai.com/api-keys) is optional. Check available models, billing and usage limits first.

Stop the backend, then edit the existing `.env` file locally:

```dotenv
VOICEFLOW_MODE=live
DEEPGRAM_API_KEY=YOUR_DEEPGRAM_KEY
OPENAI_API_KEY=
STT_MODEL=nova-3
TTS_MODEL=aura-2-thalia-en
LLM_MODEL=gpt-4.1-mini
APP_ORIGIN=http://127.0.0.1:8000
DAILY_TURNS=100
```

These are example model settings; verify support in your own provider account. Keep the remaining database, cookie and pricing settings from `.env.example`. Zero configured rates mean unknown pricing, not free usage.

Restart the application, open the React console, create a conversation, enable consent, allow microphone access and select **Start microphone**. Speak a short English sentence and click **Stop & respond**. The expected live flow is streaming transcription, business response, then synthesized audio playback. Localhost or HTTPS is required for microphone access. Typed messages may also incur TTS charges in live mode. Never commit credentials or put real personal data into the demo.

## Testing and verification

Local Windows verification on December 5, 2026:

| Check | Observed result |
| --- | --- |
| Backend integration and mocked provider tests | 12/12 passed in 4.68 seconds |
| npm installation | 119 packages added |
| npm audit | 0 vulnerabilities reported at the time of installation |
| TypeScript and Vite 6.4.6 production build | Passed; Vite build in 905 ms |
| JavaScript bundle | 235.78 KB; 73.63 KB gzip |
| React login, dashboard and conversation history | Manually verified |
| Order lookup and refund response | Manually verified |
| Escalation list and evaluation API | HTTP 200 observed |
| Live HTTP smoke checks | 5/5 passed in the original development environment |

These are local development observations, not production performance benchmarks. The npm audit result is point-in-time and does not certify the application as secure.

Run the automated checks from the repository root:

```cmd
python -m pytest -v
python tests/http_smoke.py
node --check web/app.js
node --check web/pcm-worklet.js
```

For automated browser testing (not yet verified):

```cmd
python -m pip install playwright
python -m playwright install chromium
python tests/browser_smoke.py
```

Optional paid provider integration test, using a short, consented mono PCM16 WAV recording (8–48 kHz, under 29 seconds) with the server running in live mode:

```cmd
python tests/live_voice.py sample.wav --reference "your spoken words" --accept-provider-charges
```

Add `--url http://127.0.0.1:8004` if using port 8004. The harness exercises STT, agent response, TTS and WER. Review [VERIFICATION.md](VERIFICATION.md) and the checked-in test result files for evidence and limitations. GitHub Actions is configured for backend, browser and React checks; confirm actual workflow results in the repository's Actions tab.

## Evaluation approach

Word error rate measures the edit distance between a reference transcript and a recognition hypothesis, divided by the number of reference words: `WER = (substitutions + deletions + insertions) / reference words × 100%`.

The application also tracks server-side latency and configured provider cost estimates. These are not first-audible-audio measurements or provider invoices. A customer POC should establish a representative dataset, accuracy targets, task success criteria, latency budgets, failure scenarios and cost assumptions before testing. See the [POC guide](docs/POC_GUIDE.md).

## Deployment

Docker and Compose templates are included but have not yet been runtime-verified. After configuring `.env` in demo mode:

```sh
docker compose config --quiet
docker compose up -d --build
docker compose exec app python manage.py create-user admin
docker compose logs -f app
```

The default Compose setup uses the basic web console. The React Dockerfile is available separately. The HTTPS/PostgreSQL pilot configuration is documented in the [deployment runbook](docs/DEPLOYMENT.md). Do not expose the application publicly or use real customer data until the security and release gates have been verified.

## Repository structure

```text
voiceflow-enterprise-ai-platform/
├── voiceflow/               # API, configuration, persistence, providers, evaluation
├── frontend/                # React, TypeScript, Vite and dependency lockfile
├── web/                     # Default web console and audio worklet
├── tests/                   # Integration, HTTP, browser and live voice tests
├── deploy/                  # Reverse proxy configuration
├── docs/                    # Deployment, security, POC and screenshots
├── .github/workflows/       # CI configuration
├── app.py                   # Application entry point
├── manage.py                # Local user provisioning
├── requirements.txt
├── requirements-dev.txt
├── requirements-postgres.txt
├── Dockerfile
├── Dockerfile.react
├── compose.yaml
├── compose.production.yaml
├── .env.example
├── PROJECT_SPEC.md
├── CODEX_PROMPT.md
└── VERIFICATION.md
```

## Security and privacy

The baseline includes scrypt password hashing, expiring HttpOnly session cookies, strict origin checks, per-user resource isolation, request quotas and size limits. API keys remain server-side and raw audio is not persisted by the application. Text transcripts are stored in the database; live providers may process or retain data under their own terms.

Use fictional data only. No automated payment or refund execution, real customer records, compliance certification, or third-party security audit is claimed. MFA/SSO, automated PII redaction, retention enforcement and distributed rate limiting are future work. See [SECURITY.md](docs/SECURITY.md) for the full threat model and limitations.

## Roadmap

- [x] Local Python backend, authentication and conversation workflows
- [x] React/TypeScript build and manual dashboard verification
- [x] Automated backend and mocked-provider tests
- [ ] Fix malformed static-file paths on Windows and add a favicon
- [ ] Run automated browser tests and verify GitHub Actions
- [ ] Validate live Deepgram STT/TTS and optional OpenAI integration
- [ ] Benchmark speech accuracy, task success, latency and cost on consented data
- [ ] Validate Docker/PostgreSQL, add schema migrations, backups and restore tests
- [ ] Add Redis-based coordination, distributed quotas and observability
- [ ] Implement streaming TTS, interruption handling, multilingual voice and telephony
- [ ] Explore LangGraph, RAG, MCP, agent evaluation and secure tool integration
- [ ] Add enterprise identity, security testing, Kubernetes/Helm and staged cloud deployment

## Documentation

| Document | Purpose |
| --- | --- |
| [Project specification](PROJECT_SPEC.md) | Functional requirements, architecture and roadmap |
| [Verification report](VERIFICATION.md) | Test evidence, known issues and pending checks |
| [Deployment and operations](docs/DEPLOYMENT.md) | Local, Docker, HTTPS and database operations |
| [Security and privacy](docs/SECURITY.md) | Threat model, safeguards and release boundaries |
| [POC guide](docs/POC_GUIDE.md) | Customer discovery, demo and evaluation planning |
| [Codex implementation handoff](CODEX_PROMPT.md) | AI-assisted engineering instructions and acceptance criteria |

## Provider references

- [Deepgram streaming STT](https://developers.deepgram.com/reference/speech-to-text/listen-streaming)
- [Deepgram audio encoding](https://developers.deepgram.com/docs/encoding)
- [Deepgram TTS](https://developers.deepgram.com/reference/text-to-speech/speak-request)
- [OpenAI Chat Completions API](https://platform.openai.com/docs/api-reference/chat/create)

## Maintainer

**Muzzamil Ahmed Khan** — [GitHub](https://github.com/MuzzamilAKhan) · [LinkedIn](https://www.linkedin.com/in/muzzamil-ahmed-khan-026533216/)

The project is maintained independently for learning, technical demonstration and reproducible evaluation. No affiliation with the named technology providers is implied.
