# Solutions engineering POC and interview demo

## Discovery questions
- What are the most frequent call intents? What is the current handling time and escalation rate?
- Which languages, accents, audio codecs and noise levels matter? Are users in East Asia, SEA or ANZ?
- Is the customer deploying cloud, self-hosted or hybrid? Where may audio, transcripts and logs be processed and stored?
- What security review, retention, consent and procurement requirements exist? Confirm PDPA/APPI/PIPA/Australia Privacy Act/India DPDP requirements with qualified legal/privacy teams; do not assume regional compliance.
- What defines a technical win: WER, task completion, latency, cost per completed interaction, escalation quality, uptime? Who signs off?

## 7-minute demo
1. **Problem and scope (45s):** fictional support team, repetitive requests, no payment operations. Clarify offline vs live mode.
2. **Architecture (60s):** FastAPI, PCM WebSockets, Deepgram STT/TTS, bounded agent routing, SQL persistence. Explain why separate providers and choose turn-based baseline rather than full duplex.
3. **Working flow (2m):** sign in; track VF-1001; refund generates human ticket; close ticket. If live integration has been verified, record a fictional query and play reply; otherwise show offline demo and explain missing keys. Do not pretend mocked results are live.
4. **Evaluation (1m):** show WER with known reference, p50/p95 and usage. Explain measurement boundaries and missing pricing. Present actual live evaluation only after running it.
5. **Security/reliability (1m):** auth, isolation, quota, failure handling, no raw audio stored; privacy/redaction and production gaps. Explain one failed provider scenario and fallback to text.
6. **Next steps (1m):** consented pilot corpus, latency instrumentation, PostgreSQL/Redis hardening, live tests, scoped security review, rollout plan and measurable acceptance criteria.

## Technical evaluation template
| Run | Mode/model | Audio cohort & count | WER | Task success | p95 stop-to-first-audio | Cost/turn | Failure notes |
|---|---|---|---|---|---|---|---|
| Baseline | Fill after run | Fill after run | Not measured | Not measured | Not measured | Not measured | Record errors |

Never use the current offline test count as an actual WER or customer outcome. For live benchmark, document sample rights, hardware/network, model versions, date, normalization rules, reference labels, sample size and cost calculation. Save redacted result artifacts. Distinguish total turn processing (includes recording) from stop-to-first-audio and real playback latency. Establish SLO only after baseline.

## Debugging walkthrough
Microphone -> AudioContext sample rate -> WebSocket handshake/origin/cookie -> PCM frames and backpressure -> provider authentication/model/codec -> interim and final transcript -> router and optional LLM -> TTS response -> browser autoplay -> DB history. Use stage/status and request ID to isolate component. Reproduce with a synthetic WAV via `tests/live_voice.py`; compare provider results vs frontend. Never print tokens or real transcripts in troubleshooting logs.

## Portfolio publication
Create a new GitHub repo only after reviewing code, running tests and removing `.env`, local databases and recordings. Commit your own changes with meaningful messages. Include architecture, demo screenshots, test evidence, tradeoff notes and an honest status. Use description: "AI-assisted portfolio reference for conversational voice solutions; offline flows and mock provider contracts validated, live integration tested only when evidence exists." No employer code or confidential data.
