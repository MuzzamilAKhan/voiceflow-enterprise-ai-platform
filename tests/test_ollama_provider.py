import asyncio
import json

import httpx
import pytest

from voiceflow.ollama_provider import (
    OllamaProvider,
    OllamaProviderError,
)


def test_ollama_generation(monkeypatch):
    def handler(request):
        payload = json.loads(request.content)

        assert request.url.host == "127.0.0.1"
        assert request.url.path == "/api/chat"
        assert payload["model"] == "qwen3:1.7b"
        assert payload["think"] is False
        assert payload["stream"] is False
        assert payload["options"]["num_ctx"] == 2048
        assert payload["options"]["num_predict"] == 128
        assert "authorization" not in request.headers

        return httpx.Response(
            200,
            json={
                "message": {
                    "role": "assistant",
                    "content": "Hello, I am VoiceFlow AI.",
                },
                "done": True,
                "prompt_eval_count": 50,
                "eval_count": 28,
                "total_duration": 2_000_000_000,
                "load_duration": 5_000_000,
                "eval_duration": 1_400_000_000,
            },
        )

    real_client = httpx.AsyncClient

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: real_client(
            transport=httpx.MockTransport(handler),
            **kwargs,
        ),
    )

    async def run():
        provider = OllamaProvider()

        result = await provider.generate(
            [{"role": "user", "content": "Introduce yourself"}]
        )

        assert result["provider"] == "ollama"
        assert result["content"] == "Hello, I am VoiceFlow AI."
        assert result["input_tokens"] == 50
        assert result["output_tokens"] == 28
        assert result["tokens_per_second"] == 20.0
        assert result["total_ms"] == 2000.0
        assert result["estimated_usd"] == 0.0

    asyncio.run(run())


@pytest.mark.parametrize(
    "url",
    [
        "https://ollama.com",
        "http://192.168.1.100:11434",
    ],
)
def test_reject_remote_endpoint(url):
    with pytest.raises(ValueError):
        OllamaProvider(base_url=url)


def test_ollama_unavailable(monkeypatch):
    def handler(request):
        return httpx.Response(503)

    real_client = httpx.AsyncClient

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: real_client(
            transport=httpx.MockTransport(handler),
            **kwargs,
        ),
    )

    async def run():
        provider = OllamaProvider()

        with pytest.raises(
            OllamaProviderError,
            match="ollama_unavailable",
        ):
            await provider.generate([{"role": "user", "content": "Hello"}])

    asyncio.run(run())


def test_empty_response(monkeypatch):
    def handler(request):
        return httpx.Response(
            200,
            json={
                "done": True,
                "message": {"content": ""},
            },
        )

    real_client = httpx.AsyncClient

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: real_client(
            transport=httpx.MockTransport(handler),
            **kwargs,
        ),
    )

    async def run():
        with pytest.raises(OllamaProviderError):
            await OllamaProvider().generate([{"role": "user", "content": "Hello"}])

    asyncio.run(run())
