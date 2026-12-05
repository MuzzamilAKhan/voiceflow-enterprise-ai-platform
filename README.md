# VoiceFlow AI — enterprise voice solutions engineering lab

A standalone, AI-assisted portfolio reference for a fictional e-commerce support desk. Demonstrates browser audio transport, speech recognition, bounded agent routing, speech synthesis, persistence, evaluation, and customer-facing architecture tradeoffs. **Not affiliated with Deepgram, not a previous commercial client project, and not certified production-ready.**

## Start here (Windows CMD, Python 3.13)

Extract `VoiceFlow_AI.zip`, open CMD inside the **voiceflow-ai** folder (the folder containing `app.py`, `manage.py`, `requirements.txt`). Do not run commands from its parent directory.

```cmd
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements-dev.txt
copy .env.example .env
python manage.py create-user admin
python -m pytest -q
python -m uvicorn app:app --host 127.0.0.1 --port 8000 --ws-max-size 65536
```

Choose a unique 12+ character password; the prompt deliberately doesn't display characters. Browse http://127.0.0.1:8000 and sign in as `admin`. If port 8000 is used by FinLedger, change `APP_ORIGIN` in `.env` to `http://127.0.0.1:8004`, and the server command to `--port 8004`. In Bash/macOS use `source .venv/bin/activate` and `cp .env.example .env`.

### Offline scenario (no keys, no provider charges)

1. Create a conversation; select **Track an order**. Fictional order VF-1001 is shipped.
2. Select **Request a refund**. No refund occurs; a human-review ticket is persisted.
3. Open Human review, close the ticket. Open Evaluation & metrics and calculate WER (default example: 14.3%).
4. Refresh; conversation history is retained. Delete a conversation if needed.
5. Optional browser speech synthesis can read demo replies; browser/OS voices may use an external service. Leave disabled for strictly offline use.

### Real voice (paid services may charge)

1. Create your own Deepgram project API key at https://console.deepgram.com/ . Optionally create a restricted OpenAI project key at https://platform.openai.com/api-keys . Check billing and limits first. Never paste them into a chat, commit, or frontend.
2. Stop server with Ctrl+C. Edit `.env`: set `VOICEFLOW_MODE=live`, fill `DEEPGRAM_API_KEY`, optionally `OPENAI_API_KEY`. Set `STT_MODEL`, `TTS_MODEL`, `LLM_MODEL` to supported models in your account. OpenAI is optional; without it, the deterministic support router handles replies. Typed messages may also trigger paid TTS in live mode.
3. Restart server. Sign in. Confirm consent, click Start microphone, speak in English, click Stop & respond. Approve browser mic access. Localhost or HTTPS is required. Interim STT appears as you speak. The agent responds after stopping; the returned WAV plays (or click play if autoplay is blocked). This is turn-based response generation, not full-duplex barge-in.
4. Configure unit costs in `.env` from your actual provider pricing. Unknown estimates remain unknown. Dashboard metrics include server-side processing and recording time, not first audible audio latency.
5. Optional paid integration test: record your own short WAV (mono PCM16, 8–48kHz, <29 seconds). Use `python tests/live_voice.py sample.wav --reference "your spoken words" --accept-provider-charges` with server running in live mode. If using port 8004, add `--url http://127.0.0.1:8004`. It exercises STT, agent, TTS and WER. Keep actual customer data out.

### React + TypeScript

A separate React console uses the same API and audio worklet. Default HTML/JS UI needs no npm. To compile React locally, install Node.js 22+, then from root:

```cmd
cd frontend
npm install
npm run build
cd ..
python -m uvicorn app:app --host 127.0.0.1 --port 8000 --ws-max-size 65536
```

Open `http://127.0.0.1:8000/react/`. Stop/restart the server after building. For Vite HMR, use `npm run dev`, set backend `APP_ORIGIN=http://127.0.0.1:5173` and restart backend; Vite proxy is configured for backend port 8000. Use the same hostname throughout. React source is included but npm install/build was blocked by registry DNS in the creation environment; run CI before relying on it. Generate and commit a reviewed lockfile on your machine. Do not assume these versions are the latest or vulnerability-free.

## Verification

- `python -m pytest -q`: isolated SQLite integration and mocked provider contract tests.
- `python tests/http_smoke.py`: real loopback Uvicorn HTTP workflow checks.
- `python -m pip install playwright` then `python -m playwright install chromium` and `python tests/browser_smoke.py`: browser workflow; optional `CAPTURE_DIR` environment variable saves screenshots.
- `node --check web/app.js` and `node --check web/pcm-worklet.js`: JS syntax checks.
- `test-results.txt`, `http-test-results.txt`, `browser-test-results.txt`: execution evidence with limitations. No live provider, Postgres or Docker runs claimed.

## Source map

```
voiceflow/      config, store, provider adapters, WER, FastAPI routes
web/            dependency-free console + PCM AudioWorklet
frontend/       optional React/TypeScript/Vite console
tests/         automated tests, real HTTP/browser and paid opt-in voice harness
deploy/        reverse proxy
docs/          product specification, runbook, security and POC guide
.github/       CI template
```

## Docs

- [Project specification](PROJECT_SPEC.md)
- [Codex implementation handoff](CODEX_PROMPT.md)
- [Deployment and operations](docs/DEPLOYMENT.md)
- [Security and readiness](docs/SECURITY.md)
- [Customer evaluation and demo](docs/POC_GUIDE.md)

## Upstream references

- STT streaming: https://developers.deepgram.com/reference/speech-to-text/listen-streaming
- Audio encoding: https://developers.deepgram.com/docs/encoding
- TTS: https://developers.deepgram.com/reference/text-to-speech/speak-request
- OpenAI: https://platform.openai.com/docs/api-reference/chat/create

Review current API documentation and supported models before real integration. No provider credentials, proprietary employer code, or real customer recordings are included.
