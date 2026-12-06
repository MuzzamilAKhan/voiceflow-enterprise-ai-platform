import asyncio
import uuid

import httpx
from fastapi.testclient import TestClient

from voiceflow.app import create_app
from voiceflow.config import Settings
from voiceflow.providers import Providers
from voiceflow.ollama_provider import (
    OllamaProvider,
    OllamaProviderError,
)


async def fake_generate(self, messages):
    return {
        "content": "Hello, I am VoiceFlow AI.",
        "provider": "ollama",
        "model": self.model,
        "input_tokens": 50,
        "output_tokens": 20,
        "total_ms": 2000.0,
        "load_ms": 5.0,
        "tokens_per_second": 15.0,
        "estimated_usd": 0.0,
    }


def send(client, cid, text):
    return client.post(
        "/api/turns",
        json={
            "conversation_id": cid,
            "request_id": str(uuid.uuid4()),
            "text": text,
        },
    )


def login(client):
    response = client.post(
        "/api/login",
        json={
            "username": "alice",
            "password": "strong-password-1",
        },
    )
    assert response.status_code == 200


def conversation(client):
    response = client.post(
        "/api/conversations",
        json={"title": "Ollama integration test"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_ollama_provider_selection(monkeypatch):
    monkeypatch.setattr(
        OllamaProvider,
        "generate",
        fake_generate,
    )

    async def run():
        settings = Settings(
            mode="demo",
            llm_provider="ollama",
        )

        provider = Providers(settings)

        reply, intent, inp, out = await provider.answer(
            "Introduce yourself",
            [],
        )

        assert settings.llm_enabled is True
        assert settings.active_llm_model == "qwen3:1.7b"
        assert reply == "Hello, I am VoiceFlow AI."
        assert intent == "general"
        assert (inp, out) == (50, 20)

    asyncio.run(run())


def test_business_router_bypasses_ollama(monkeypatch):
    async def unexpected_call(self, messages):
        raise AssertionError("Business routing must not call Ollama")

    monkeypatch.setattr(
        OllamaProvider,
        "generate",
        unexpected_call,
    )

    async def run():
        provider = Providers(
            Settings(
                llm_provider="ollama",
            )
        )

        reply, intent, inp, out = await provider.answer(
            "Where is order VF-1001?",
            [],
        )

        assert intent == "lookup_order"
        assert "Shipped" in reply
        assert (inp, out) == (0, 0)

        _, intent, _, _ = await provider.answer(
            "I want a refund",
            [],
        )

        assert intent == "escalate"

        _, intent, _, _ = await provider.answer(
            "What are your support hours?",
            [],
        )

        assert intent == "hours"

    asyncio.run(run())


def test_ollama_failure_has_no_paid_fallback(
    monkeypatch,
):
    async def unavailable(self, messages):
        raise OllamaProviderError("ollama_unavailable")

    def unexpected_http(*args, **kwargs):
        raise AssertionError("Unexpected external HTTP request")

    monkeypatch.setattr(
        OllamaProvider,
        "generate",
        unavailable,
    )

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        unexpected_http,
    )

    async def run():
        provider = Providers(
            Settings(
                mode="live",
                deepgram_key="mock-deepgram-key",
                openai_key="mock-unused-openai-key",
                llm_provider="ollama",
            )
        )

        reply, intent, inp, out = await provider.answer(
            "Hello",
            [],
        )

        assert intent == "general"
        assert "fictional" in reply
        assert (inp, out) == (0, 0)

    asyncio.run(run())


def test_bounded_conversation_context():
    provider = Providers(
        Settings(
            llm_provider="ollama",
            llm_history_turns=2,
            llm_history_chars=100,
        )
    )

    history = [
        {
            "status": "complete",
            "text": "Old message",
            "reply": "Old response",
        },
        {
            "status": "failed",
            "text": "Failed message",
            "reply": "Failed response",
        },
        {
            "status": "complete",
            "text": "I prefer English",
            "reply": "Noted",
        },
        {
            "status": "complete",
            "text": "Keep replies short",
            "reply": "Certainly",
        },
    ]

    messages = provider.build_messages(
        "Can you help me?",
        history,
        "Fictional store support",
    )

    contents = [message["content"] for message in messages]

    assert messages[0]["role"] == "system"
    assert "Old message" not in contents
    assert "Failed message" not in contents
    assert "I prefer English" in contents
    assert "Keep replies short" in contents
    assert len(messages) == 6

    assert messages[-1] == {
        "role": "user",
        "content": "Can you help me?",
    }


def test_application_ollama_conversation_memory(
    tmp_path,
    monkeypatch,
):
    captured = []

    async def capture(self, messages):
        captured.append(messages)
        return await fake_generate(self, messages)

    monkeypatch.setattr(
        OllamaProvider,
        "generate",
        capture,
    )

    settings = Settings(
        database_url=(f"sqlite:///{tmp_path}/ollama.db"),
        mode="demo",
        llm_provider="ollama",
    )

    app = create_app(settings)

    app.state.store.create_user(
        "alice",
        "strong-password-1",
    )

    with TestClient(app) as client:
        login(client)

        profile = client.get("/api/me").json()

        assert profile["llm_enabled"] is True
        assert profile["llm_provider"] == "ollama"
        assert profile["llm_model"] == "qwen3:1.7b"

        cid = conversation(client)

        response = send(
            client,
            cid,
            "My preferred language is English",
        )

        assert response.status_code == 200

        first = response.json()["turn"]

        assert first["status"] == "complete"
        assert first["input_tokens"] == 50
        assert first["output_tokens"] == 20
        assert first["estimated_usd"] == 0.0

        response = send(
            client,
            cid,
            "What is my preferred language?",
        )

        assert response.status_code == 200

        assert any(
            message["content"] == "My preferred language is English"
            for message in captured[1]
        )

        # A different conversation must not inherit
        # context from the previous conversation.
        another = conversation(client)

        response = send(
            client,
            another,
            "Hello",
        )

        assert response.status_code == 200

        assert not any(
            message["content"] == "My preferred language is English"
            for message in captured[2]
        )

        history = client.get(f"/api/conversations/{cid}").json()

        assert len(history) == 2


def test_local_tokens_do_not_increase_live_cost(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        OllamaProvider,
        "generate",
        fake_generate,
    )

    class MockVoiceProvider(Providers):
        async def speak(self, text):
            return b"RIFFmock"

    settings = Settings(
        database_url=(f"sqlite:///{tmp_path}/cost.db"),
        mode="live",
        deepgram_key="mock-key",
        llm_provider="ollama",
        tts_usd_1000_chars=0.03,
        llm_usd_million_input=0,
        llm_usd_million_output=0,
    )

    app = create_app(
        settings,
        MockVoiceProvider(settings),
    )

    app.state.store.create_user(
        "alice",
        "strong-password-1",
    )

    with TestClient(app) as client:
        login(client)
        cid = conversation(client)

        response = send(
            client,
            cid,
            "Introduce yourself",
        )

        assert response.status_code == 200

        turn = response.json()["turn"]

        assert turn["status"] == "complete"
        assert turn["input_tokens"] == 50
        assert turn["output_tokens"] == 20

        expected_cost = len(turn["reply"]) * 0.03 / 1000

        assert abs(turn["estimated_usd"] - expected_cost) < 1e-9
