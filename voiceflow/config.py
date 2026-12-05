import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

@dataclass(frozen=True)
class Settings:
    database_url: str = 'sqlite:///./data/voiceflow.db'
    mode: str = 'demo'
    deepgram_key: str = ''
    openai_key: str = ''
    stt_model: str = 'nova-3'
    tts_model: str = 'aura-2-thalia-en'
    llm_model: str = 'gpt-4.1-mini'
    origin: str = 'http://127.0.0.1:8000'
    secure_cookie: bool = False
    max_audio_seconds: int = 30
    daily_turns: int = 100
    stt_usd_minute: float = 0.0
    tts_usd_1000_chars: float = 0.0
    llm_usd_million_input: float = 0.0
    llm_usd_million_output: float = 0.0

    @classmethod
    def from_env(cls):
        s = cls(database_url=os.getenv('DATABASE_URL', cls.database_url), mode=os.getenv('VOICEFLOW_MODE','demo'),
                deepgram_key=os.getenv('DEEPGRAM_API_KEY',''), openai_key=os.getenv('OPENAI_API_KEY',''),
                stt_model=os.getenv('STT_MODEL',cls.stt_model), tts_model=os.getenv('TTS_MODEL',cls.tts_model),
                llm_model=os.getenv('LLM_MODEL',cls.llm_model), origin=os.getenv('APP_ORIGIN',cls.origin).rstrip('/'),
                secure_cookie=os.getenv('SECURE_COOKIE','false').lower()=='true', daily_turns=int(os.getenv('DAILY_TURNS','100')),
                stt_usd_minute=float(os.getenv('STT_USD_MINUTE','0')), tts_usd_1000_chars=float(os.getenv('TTS_USD_1000_CHARS','0')),
                llm_usd_million_input=float(os.getenv('LLM_USD_MILLION_INPUT','0')), llm_usd_million_output=float(os.getenv('LLM_USD_MILLION_OUTPUT','0')))
        if s.mode not in ('demo','live') or (s.mode=='live' and not s.deepgram_key):
            raise ValueError('Use demo or live mode; live requires DEEPGRAM_API_KEY')
        if s.origin.startswith('https://') and not s.secure_cookie:
            raise ValueError('HTTPS deployment requires SECURE_COOKIE=true')
        if s.daily_turns < 1 or min(s.stt_usd_minute,s.tts_usd_1000_chars,s.llm_usd_million_input,s.llm_usd_million_output)<0:
            raise ValueError('Invalid quota or cost configuration')
        return s
