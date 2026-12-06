import math
import os

from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    database_url: str = "sqlite:///./data/voiceflow.db"
    mode: str = "demo"
    deepgram_key: str = ""
    openai_key: str = ""

    stt_model: str = "nova-3"
    tts_model: str = "aura-2-thalia-en"
    llm_model: str = "gpt-4.1-mini"

    origin: str = "http://127.0.0.1:8000"
    secure_cookie: bool = False

    max_audio_seconds: int = 30
    daily_turns: int = 100

    stt_usd_minute: float = 0.0
    tts_usd_1000_chars: float = 0.0
    llm_usd_million_input: float = 0.0
    llm_usd_million_output: float = 0.0

    # LLM provider configuration.
    llm_provider: str = "auto"

    # Local Ollama configuration.
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:1.7b"
    ollama_timeout_seconds: float = 60.0
    ollama_context_window: int = 2048
    ollama_max_tokens: int = 128
    ollama_temperature: float = 0.2
    ollama_keep_alive: str = "10m"

    # Bounded conversation context.
    llm_history_turns: int = 6
    llm_history_chars: int = 2400

    @property
    def effective_llm_provider(self) -> str:
        # Preserve legacy behavior for existing installations.
        if self.llm_provider == "auto":
            if self.mode == "live" and self.openai_key:
                return "openai"

            return "deterministic"

        if self.llm_provider == "openai":
            if self.mode == "live" and self.openai_key:
                return "openai"

            return "deterministic"

        return self.llm_provider

    @property
    def llm_enabled(self) -> bool:
        return self.effective_llm_provider in (
            "ollama",
            "openai",
        )

    @property
    def active_llm_model(self) -> str | None:
        provider = self.effective_llm_provider

        if provider == "ollama":
            return self.ollama_model

        if provider == "openai":
            return self.llm_model

        return None

    @classmethod
    def from_env(cls):
        s = cls(
            database_url=os.getenv("DATABASE_URL", cls.database_url),
            mode=os.getenv("VOICEFLOW_MODE", cls.mode).strip().lower(),
            deepgram_key=os.getenv("DEEPGRAM_API_KEY", ""),
            openai_key=os.getenv("OPENAI_API_KEY", ""),
            stt_model=os.getenv("STT_MODEL", cls.stt_model),
            tts_model=os.getenv("TTS_MODEL", cls.tts_model),
            llm_model=os.getenv("LLM_MODEL", cls.llm_model),
            origin=os.getenv("APP_ORIGIN", cls.origin).rstrip("/"),
            secure_cookie=os.getenv("SECURE_COOKIE", "false").lower() == "true",
            max_audio_seconds=int(
                os.getenv(
                    "MAX_AUDIO_SECONDS",
                    str(cls.max_audio_seconds),
                )
            ),
            daily_turns=int(os.getenv("DAILY_TURNS", str(cls.daily_turns))),
            stt_usd_minute=float(os.getenv("STT_USD_MINUTE", "0")),
            tts_usd_1000_chars=float(os.getenv("TTS_USD_1000_CHARS", "0")),
            llm_usd_million_input=float(os.getenv("LLM_USD_MILLION_INPUT", "0")),
            llm_usd_million_output=float(os.getenv("LLM_USD_MILLION_OUTPUT", "0")),
            llm_provider=os.getenv("LLM_PROVIDER", cls.llm_provider).strip().lower(),
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", cls.ollama_base_url).rstrip(
                "/"
            ),
            ollama_model=os.getenv("OLLAMA_MODEL", cls.ollama_model).strip(),
            ollama_timeout_seconds=float(
                os.getenv(
                    "OLLAMA_TIMEOUT_SECONDS",
                    str(cls.ollama_timeout_seconds),
                )
            ),
            ollama_context_window=int(
                os.getenv(
                    "OLLAMA_CONTEXT_WINDOW",
                    str(cls.ollama_context_window),
                )
            ),
            ollama_max_tokens=int(
                os.getenv(
                    "OLLAMA_MAX_TOKENS",
                    str(cls.ollama_max_tokens),
                )
            ),
            ollama_temperature=float(
                os.getenv(
                    "OLLAMA_TEMPERATURE",
                    str(cls.ollama_temperature),
                )
            ),
            ollama_keep_alive=os.getenv(
                "OLLAMA_KEEP_ALIVE",
                cls.ollama_keep_alive,
            ),
            llm_history_turns=int(
                os.getenv(
                    "LLM_HISTORY_TURNS",
                    str(cls.llm_history_turns),
                )
            ),
            llm_history_chars=int(
                os.getenv(
                    "LLM_HISTORY_CHARS",
                    str(cls.llm_history_chars),
                )
            ),
        )

        if s.mode not in ("demo", "live"):
            raise ValueError("VOICEFLOW_MODE must be demo or live")

        if s.mode == "live" and not s.deepgram_key:
            raise ValueError("Live mode requires DEEPGRAM_API_KEY")

        if s.origin.startswith("https://") and not s.secure_cookie:
            raise ValueError("HTTPS deployment requires SECURE_COOKIE=true")

        rates = (
            s.stt_usd_minute,
            s.tts_usd_1000_chars,
            s.llm_usd_million_input,
            s.llm_usd_million_output,
        )

        if (
            s.daily_turns < 1
            or s.max_audio_seconds < 1
            or any(not math.isfinite(r) or r < 0 for r in rates)
        ):
            raise ValueError("Invalid quota or cost configuration")

        if s.llm_provider not in (
            "auto",
            "deterministic",
            "ollama",
            "openai",
        ):
            raise ValueError("Invalid LLM_PROVIDER")

        if s.llm_provider == "openai" and (s.mode != "live" or not s.openai_key):
            raise ValueError("OpenAI requires live mode and OPENAI_API_KEY")

        if not 0 <= s.llm_history_turns <= 12:
            raise ValueError("Invalid LLM history turn limit")

        if not 0 <= s.llm_history_chars <= 8000:
            raise ValueError("Invalid LLM history character limit")

        if s.effective_llm_provider == "ollama":
            if s.ollama_base_url not in (
                "http://127.0.0.1:11434",
                "http://localhost:11434",
            ):
                raise ValueError("Ollama must use a local endpoint")

            if not s.ollama_model or "cloud" in s.ollama_model.lower():
                raise ValueError("A local Ollama model is required")

            if not (
                math.isfinite(s.ollama_timeout_seconds)
                and 0 < s.ollama_timeout_seconds <= 300
            ):
                raise ValueError("Invalid Ollama timeout")

            if not 512 <= s.ollama_context_window <= 8192:
                raise ValueError("Invalid Ollama context window")

            if not 1 <= s.ollama_max_tokens <= 1024:
                raise ValueError("Invalid Ollama output token limit")

            if not 0 <= s.ollama_temperature <= 2:
                raise ValueError("Invalid Ollama temperature")

        return s
