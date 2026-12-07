import asyncio
import uuid

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text

from voiceflow.app import create_app
from voiceflow.config import Settings
from voiceflow.ollama_provider import OllamaProvider, OllamaProviderError
from voiceflow.store import Store


def test_provider_health_contract(monkeypatch):
    mode = ["available"]
    def handler(request):
        assert request.method == "GET"
        assert request.url.path == "/api/tags"
        assert request.url.host == "127.0.0.1"
        assert "authorization" not in request.headers
        if mode[0] == "unavailable":
            raise httpx.ConnectError("offline", request=request)
        return httpx.Response(200, json={"models": [{"name": "qwen3:1.7b"}] if mode[0] == "available" else []})
    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    async def run():
        provider = OllamaProvider()
        for status in ("available", "model_missing", "unavailable"):
            mode[0] = status
            assert (await provider.health())["status"] == status
    asyncio.run(run())


def test_observability_fallback_recovery_and_history(tmp_path, monkeypatch):
    online = [True]
    async def generate(self, messages):
        if not online[0]:
            raise OllamaProviderError("ollama_unavailable")
        return {"content": "Hello from local AI.", "input_tokens": 12, "output_tokens": 5,
                "total_ms": 300, "load_ms": 0, "tokens_per_second": 20.0}
    async def health(self):
        return {"status": "available" if online[0] else "unavailable"}
    monkeypatch.setattr(OllamaProvider, "generate", generate)
    monkeypatch.setattr(OllamaProvider, "health", health)
    url = f"sqlite:///{tmp_path}/existing.db"
    # Simulate an existing database without the new table.
    old = Store(url)
    old.create_user("alice", "strong-password-1")
    user = old.user(old.login("alice", "strong-password-1"))["id"]
    cid = old.create_conversation(user, "Existing conversation")["id"]
    tid = old.reserve(user, cid, str(uuid.uuid4()), "old message", "text")
    old.finish(tid, user, {"status": "complete", "reply": "old reply"})
    with old.engine.begin() as conn:
        conn.execute(text("DROP TABLE turn_telemetry"))
    old.engine.dispose()
    settings = Settings(database_url=url, mode="demo", llm_provider="ollama")
    app = create_app(settings)
    assert "turn_telemetry" in inspect(app.state.store.engine).get_table_names()
    with TestClient(app) as client:
        assert client.get("/api/provider-health").status_code == 401
        assert client.post("/api/login", json={"username": "alice", "password": "strong-password-1"}).status_code == 200
        assert client.get("/api/provider-health").json()["status"] == "available"
        def send(message, request_id=None):
            response = client.post("/api/turns", json={"conversation_id": cid, "request_id": request_id or str(uuid.uuid4()), "text": message})
            assert response.status_code == 200
            return response.json()["turn"]
        rid = str(uuid.uuid4())
        first = send("Hello", rid)
        assert first["actual_provider"] == "ollama" and first["actual_model"] == "qwen3:1.7b"
        assert first["tokens_per_second"] == 20.0 and first["estimated_usd"] == 0
        assert send("Hello", rid)["id"] == first["id"]
        online[0] = False
        assert client.get("/api/provider-health").json()["status"] == "unavailable"
        fallback = send("Hello again")
        assert fallback["status"] == "complete" and fallback["actual_provider"] == "deterministic"
        assert fallback["fallback_reason"] == "ollama_unavailable" and fallback["input_tokens"] == 0
        order = send("Where is order VF-1001?")
        assert order["actual_provider"] == "deterministic" and order["fallback_reason"] is None
        online[0] = True
        assert send("Hello once more")["actual_provider"] == "ollama"
        rows = client.get("/api/conversations/" + cid).json()
        assert len(rows) == 5 and rows[0]["actual_provider"] is None and rows[0]["reply"] == "old reply"
        assert client.delete("/api/conversations/" + cid).status_code == 200
        with app.state.store.engine.connect() as conn:
            assert conn.scalar(text("SELECT COUNT(*) FROM turn_telemetry")) == 0
    app.state.store.engine.dispose()
