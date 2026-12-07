import asyncio, base64, logging, time, uuid
from collections import defaultdict, deque
from pathlib import Path
from fastapi import (
    FastAPI,
    Request,
    Response,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
    Depends,
)
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from .config import Settings
from .store import Store
from .providers import Providers, ProviderError
from .evaluation import wer

log = logging.getLogger("voiceflow")
ROOT = Path(__file__).resolve().parents[1]


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


class NewConversation(BaseModel):
    title: str = Field(min_length=1, max_length=100)


class TextTurn(BaseModel):
    conversation_id: uuid.UUID
    request_id: uuid.UUID
    text: str = Field(min_length=1, max_length=1200)


class Eval(BaseModel):
    reference: str = Field(min_length=1, max_length=4000)
    hypothesis: str = Field(max_length=4000)


class Start(BaseModel):
    conversation_id: uuid.UUID
    request_id: uuid.UUID
    sample_rate: int = Field(ge=8000, le=48000)
    consent: bool


def create_app(settings=None, providers=None):
    s = settings or Settings.from_env()
    store = Store(s.database_url)
    p = providers or Providers(s)
    api = FastAPI(title="VoiceFlow AI", version="1.0.0", docs_url=None, redoc_url=None)
    api.state.store = store
    active = set()
    attempts = defaultdict(deque)

    def allowed_origin(origin):
        return origin == s.origin or (
            not s.secure_cookie
            and origin in ("http://localhost:8000", "http://127.0.0.1:8000")
        )

    def rate(key, limit, period):
        now = time.monotonic()
        q = attempts[key]
        while q and q[0] < now - period:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        if len(attempts) > 10000:
            for k in list(attempts):
                if not attempts[k] or attempts[k][-1] < now - 600:
                    attempts.pop(k, None)
            if len(attempts) > 10000:
                attempts.pop(next(iter(attempts)))
        return True

    @api.middleware("http")
    async def guard(req, call_next):
        start = time.perf_counter()
        request_id = uuid.uuid4().hex[:12]
        if (
            req.method not in ("GET", "HEAD", "OPTIONS")
            and req.headers.get("origin")
            and not allowed_origin(req.headers["origin"])
        ):
            return JSONResponse({"detail": "Origin rejected"}, 403)
        # Bound request bodies even when transfer encoding is chunked.
        if req.method in ("POST", "PATCH", "PUT"):
            body = bytearray()
            async for chunk in req.stream():
                body.extend(chunk)
                if len(body) > 32768:
                    return JSONResponse({"detail": "Request too large"}, 413)
            req._body = bytes(body)
        res = await call_next(req)
        res.headers.update(
            {
                "X-Request-ID": request_id,
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "no-referrer",
                "Permissions-Policy": "microphone=(self), camera=()",
                "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
            }
        )
        if req.url.path.startswith("/api/"):
            res.headers["Cache-Control"] = "no-store"
        log.info(
            "request=%s method=%s status=%s ms=%.1f",
            request_id,
            req.method,
            res.status_code,
            (time.perf_counter() - start) * 1000,
        )
        return res

    def current(req: Request):
        user = store.user(req.cookies.get("vf_session"))
        if not user:
            raise HTTPException(401, "Sign in required")
        return user

    def owned(u, cid):
        if not store.owns(u["id"], cid):
            raise HTTPException(404, "Conversation not found")

    @api.get("/health")
    def health():
        return {"status": "ok", "mode": s.mode}

    @api.get("/ready")
    def ready():
        from sqlalchemy import text

        with store.engine.connect() as c:
            c.execute(text("SELECT 1"))
        return {"status": "ready"}

    @api.post("/api/login")
    async def login(data: Login, req: Request, res: Response):
        if not rate(
            "login:" + str(req.client.host if req.client else "unknown"), 10, 300
        ):
            raise HTTPException(429, "Too many login attempts")
        token = await asyncio.to_thread(store.login, data.username, data.password)
        if not token:
            raise HTTPException(401, "Invalid credentials")
        res.set_cookie(
            "vf_session",
            token,
            httponly=True,
            secure=s.secure_cookie,
            samesite="strict",
            max_age=28800,
            path="/",
        )
        return {"username": data.username}

    @api.post("/api/logout")
    def logout(req: Request, res: Response):
        store.logout(req.cookies.get("vf_session"))
        res.delete_cookie(
            "vf_session",
            path="/",
            secure=s.secure_cookie,
            httponly=True,
            samesite="strict",
        )
        return {"ok": True}

    @api.get("/api/me")
    def me(u=Depends(current)):
        return {
            "username": u["username"],
            "mode": s.mode,
            "llm_enabled": s.llm_enabled,
            "llm_provider": s.effective_llm_provider,
            "llm_model": s.active_llm_model,
            "max_audio_seconds": s.max_audio_seconds,
        }

    @api.get("/api/provider-health")
    async def provider_health(u=Depends(current)):
        provider = s.effective_llm_provider
        status = "not_required" if provider == "deterministic" else "not_checked"
        if provider == "ollama":
            adapter = getattr(p, "ollama", None)
            status = (await adapter.health())["status"] if adapter else "unavailable"
        return {"provider": provider, "model": s.active_llm_model, "status": status}

    @api.get("/api/conversations")
    def list_c(u=Depends(current)):
        return store.list_conversations(u["id"])

    @api.post("/api/conversations", status_code=201)
    def create_c(data: NewConversation, u=Depends(current)):
        if not data.title.strip():
            raise HTTPException(422, "Title required")
        if len(store.list_conversations(u["id"])) >= 100:
            raise HTTPException(409, "Conversation limit reached")
        return store.create_conversation(u["id"], data.title.strip())

    @api.get("/api/conversations/{cid}")
    def history(cid: uuid.UUID, u=Depends(current)):
        owned(u, str(cid))
        return store.history(u["id"], str(cid))

    @api.delete("/api/conversations/{cid}")
    async def erase(cid: uuid.UUID, u=Depends(current)):
        owned(u, str(cid))
        if u["id"] in active:
            raise HTTPException(409, "Wait until the active turn completes")
        store.erase(u["id"], str(cid))
        return {"deleted": True}

    @api.get("/api/metrics")
    def metrics(u=Depends(current)):
        return store.metrics(u["id"])

    @api.get("/api/escalations")
    def tickets(u=Depends(current)):
        return store.tickets(u["id"])

    @api.post("/api/escalations/{tid}/close")
    def close_ticket(tid: uuid.UUID, u=Depends(current)):
        if not store.close_ticket(u["id"], str(tid)):
            raise HTTPException(404, "Ticket not found")
        return {"closed": True}

    @api.post("/api/evaluate")
    def evaluate(data: Eval, u=Depends(current)):
        try:
            return wer(data.reference, data.hypothesis)
        except ValueError as e:
            raise HTTPException(422, str(e))

    async def process(
        u,
        cid,
        rid,
        text,
        source,
        stt_ms=0,
        audio_seconds=0,
        emit=None,
        quota_reserved=False,
    ):
        existing = store.get_request(u["id"], rid)
        if existing:
            if existing["conversation_id"] != cid or existing["text"] != text:
                raise HTTPException(409, "Request ID already used for different input")
            return {"turn": existing, "replayed": True, "audio": None}
        try:
            if not quota_reserved:
                store.consume_quota(u["id"], s.daily_turns)
            tid = store.reserve(u["id"], cid, rid, text, source)
        except ValueError as e:
            raise HTTPException(429, str(e))
        except IntegrityError:
            raise HTTPException(409, "Request already exists")
        start = time.perf_counter()
        result = dict(stt_ms=stt_ms, audio_seconds=audio_seconds)
        audio = None
        try:
            if emit:
                await emit({"type": "stage", "stage": "thinking"})
            history = store.history(u["id"], cid)
            a = time.perf_counter()
            answer = await p.answer(text, history)
            reply, intent, inp, out = answer
            # Custom/legacy adapters can still return a plain four-item tuple.
            telemetry = getattr(answer, "telemetry", None)
            if telemetry is not None:
                result["telemetry"] = telemetry
            result.update(
                reply=reply,
                intent=intent,
                input_tokens=inp,
                output_tokens=out,
                agent_ms=(time.perf_counter() - a) * 1000,
            )
            if emit:
                await emit({"type": "stage", "stage": "speaking"})
            a = time.perf_counter()
            try:
                audio = await p.speak(reply)
            except ProviderError:
                result["error"] = (
                    "tts_unavailable"  # text and human ticket still useful
                )
            result.update(
                tts_ms=(time.perf_counter() - a) * 1000,
                tts_chars=len(reply) if audio else 0,
                status="complete",
            )
        except asyncio.CancelledError:
            store.finish(
                tid, u["id"], {**result, "status": "failed", "error": "cancelled"}
            )
            raise
        except Exception as exc:
            result.update(
                status="failed",
                error=str(exc) if isinstance(exc, ProviderError) else "internal_error",
            )
            log.warning("turn_failed type=%s", type(exc).__name__)
        result["total_ms"] = stt_ms + (time.perf_counter() - start) * 1000
        prices = [
            (audio_seconds, s.stt_usd_minute / 60),
            (result.get("tts_chars", 0), s.tts_usd_1000_chars / 1000),
        ]

        # Local Ollama tokens have no external LLM API fees.
        # Only OpenAI tokens are included in token-based cost estimates.
        if s.effective_llm_provider == "openai":
            prices.extend(
                [
                    (result.get("input_tokens", 0), s.llm_usd_million_input / 1e6),
                    (result.get("output_tokens", 0), s.llm_usd_million_output / 1e6),
                ]
            )

        active_prices = [(quantity, rate) for quantity, rate in prices if quantity > 0]

        # Demo is text-only and has no external provider fees.
        # In live mode, missing rates or usage remain unknown.
        if s.mode == "demo":
            result["estimated_usd"] = 0.0
        elif active_prices and all(rate > 0 for _, rate in active_prices):
            result["estimated_usd"] = sum(
                quantity * rate for quantity, rate in active_prices
            )
        else:
            result["estimated_usd"] = None

        row = store.finish(
            tid,
            u["id"],
            result,
            escalate=result.get("intent") == "escalate"
            and result["status"] == "complete",
        )
        return {
            "turn": row,
            "replayed": False,
            "audio": base64.b64encode(audio).decode() if audio else None,
        }

    @api.post("/api/turns")
    async def turn(data: TextTurn, u=Depends(current)):
        cid = str(data.conversation_id)
        owned(u, cid)
        if not data.text.strip():
            raise HTTPException(422, "Text required")
        if u["id"] in active:
            raise HTTPException(409, "A turn is already active")
        if not rate("turn:" + u["id"], 10, 60):
            raise HTTPException(429, "Too many requests")
        active.add(u["id"])
        try:
            return await process(
                u, cid, str(data.request_id), data.text.strip(), "text"
            )
        finally:
            active.discard(u["id"])

    @api.websocket("/ws/voice")
    async def voice(ws: WebSocket):
        if not allowed_origin(ws.headers.get("origin")):
            await ws.close(code=1008)
            return
        u = store.user(ws.cookies.get("vf_session"))
        if not u or u["id"] in active or not rate("voice:" + u["id"], 10, 60):
            await ws.close(code=1008)
            return
        active.add(u["id"])
        await ws.accept()

        async def emit(data):
            await ws.send_json(data)

        try:
            if s.mode != "live":
                raise ProviderError("microphone_requires_live_mode")
            start = Start.model_validate(await asyncio.wait_for(ws.receive_json(), 5))
            cid = str(start.conversation_id)
            owned(u, cid)
            if not start.consent:
                raise ProviderError("consent_required")
            if store.get_request(u["id"], str(start.request_id)):
                raise ProviderError("request_already_used")
            try:
                store.consume_quota(u["id"], s.daily_turns)
            except ValueError as exc:
                raise ProviderError(str(exc))
            await emit({"type": "stage", "stage": "listening"})
            t = time.perf_counter()
            text, seconds = await p.transcribe(
                ws, start.sample_rate, s.max_audio_seconds, emit
            )
            if not text:
                raise ProviderError("no_speech_detected")
            if len(text) > 1200:
                raise ProviderError("transcript_too_long")
            out = await process(
                u,
                cid,
                str(start.request_id),
                text,
                "voice",
                (time.perf_counter() - t) * 1000,
                seconds,
                emit,
                quota_reserved=True,
            )
            await emit({"type": "result", **out})
        except WebSocketDisconnect:
            pass
        except Exception as exc:
            try:
                await emit(
                    {
                        "type": "error",
                        "message": (
                            str(exc)
                            if isinstance(exc, ProviderError)
                            else (
                                str(exc.detail)
                                if isinstance(exc, HTTPException)
                                else "voice_session_failed"
                            )
                        ),
                    }
                )
            except Exception:
                pass
        finally:
            active.discard(u["id"])
            try:
                await ws.close()
            except Exception:
                pass

    if (ROOT / "frontend" / "dist" / "index.html").is_file():
        api.mount(
            "/react",
            StaticFiles(directory=ROOT / "frontend" / "dist", html=True),
            name="react",
        )
    api.mount("/assets", StaticFiles(directory=ROOT / "web"), name="assets")

    @api.get("/", include_in_schema=False)
    def index():
        return FileResponse(ROOT / "web" / "index.html")

    return api
