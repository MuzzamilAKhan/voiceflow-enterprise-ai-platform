"""Local Ollama LLM provider for VoiceFlow AI."""

import asyncio
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class OllamaProviderError(Exception):
    """Raised when local LLM inference cannot be completed."""


class OllamaProvider:
    """Asynchronous, local-only LLM inference adapter."""

    def __init__(
        self,
        model: str = "qwen3:1.7b",
        base_url: str = "http://127.0.0.1:11434",
        timeout_seconds: float = 60.0,
        context_window: int = 2048,
        max_tokens: int = 128,
        temperature: float = 0.2,
        keep_alive: str = "10m",
    ):
        base_url = base_url.rstrip("/")

        if base_url not in (
            "http://127.0.0.1:11434",
            "http://localhost:11434",
        ):
            raise ValueError("Ollama must use a local endpoint")

        if not model.strip() or model.lower().endswith("-cloud"):
            raise ValueError("A local Ollama model is required")

        if timeout_seconds <= 0:
            raise ValueError("Invalid Ollama timeout")

        if context_window < 512 or max_tokens < 1:
            raise ValueError("Invalid Ollama token limits")

        if not 0 <= temperature <= 2:
            raise ValueError("Invalid Ollama temperature")

        self.model = model
        self.base_url = base_url
        self.timeout_seconds = timeout_seconds
        self.context_window = context_window
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.keep_alive = keep_alive

        # Limit CPU and RAM pressure within this process.
        self._semaphore = asyncio.Semaphore(1)

    async def health(self) -> dict[str, str]:
        """Check local model discovery without loading or generating tokens."""
        try:
            async with asyncio.timeout(3):
                async with httpx.AsyncClient(
                    timeout=3, trust_env=False, follow_redirects=False
                ) as client:
                    response = await client.get(f"{self.base_url}/api/tags")
                    response.raise_for_status()
                    data = response.json()
            models = data["models"]
            if not isinstance(models, list) or any(not isinstance(m, dict) for m in models):
                raise ValueError("invalid model list")
            found = any(self.model in (m.get("name"), m.get("model")) for m in models)
            return {"status": "available" if found else "model_missing"}
        except (httpx.HTTPError, TimeoutError, KeyError, TypeError, ValueError, AttributeError):
            return {"status": "unavailable"}

    async def generate(
        self,
        messages: list[dict[str, str]],
    ) -> dict[str, Any]:

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "think": False,
            "keep_alive": self.keep_alive,
            "options": {
                "num_ctx": self.context_window,
                "num_predict": self.max_tokens,
                "temperature": self.temperature,
            },
        }

        try:
            async with asyncio.timeout(self.timeout_seconds):
                async with self._semaphore:
                    async with httpx.AsyncClient(
                        timeout=self.timeout_seconds,
                        trust_env=False,
                        follow_redirects=False,
                    ) as client:
                        response = await client.post(
                            f"{self.base_url}/api/chat",
                            json=payload,
                        )

                        response.raise_for_status()
                        data = response.json()

            if data.get("done") is not True:
                raise ValueError("Incomplete Ollama response")

            message = data["message"]
            content = message["content"]

            if not isinstance(content, str) or not content.strip():
                raise ValueError("Empty Ollama response")

            input_tokens = max(0, int(data.get("prompt_eval_count", 0)))
            output_tokens = max(0, int(data.get("eval_count", 0)))

            generation_ns = max(0, int(data.get("eval_duration", 0)))

            tokens_per_second = (
                output_tokens * 1_000_000_000 / generation_ns if generation_ns else 0.0
            )

            return {
                "content": content.strip()[:1200],
                "provider": "ollama",
                "model": self.model,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_ms": max(0, int(data.get("total_duration", 0))) / 1_000_000,
                "load_ms": max(0, int(data.get("load_duration", 0))) / 1_000_000,
                "tokens_per_second": round(tokens_per_second, 2),
                "estimated_usd": 0.0,
            }

        except (
            httpx.HTTPError,
            TimeoutError,
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
            OverflowError,
        ) as exc:
            logger.warning(
                "ollama_inference_failed type=%s",
                type(exc).__name__,
            )

            raise OllamaProviderError("ollama_unavailable") from exc
