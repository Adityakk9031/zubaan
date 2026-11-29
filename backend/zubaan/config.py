"""Central settings, read once from environment / backend/.env."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    mock: bool
    sarvam_api_key: str
    sarvam_base_url: str

    stt_model: str
    stt_mode: str

    tts_model: str
    tts_speaker: str
    tts_sample_rate: int
    tts_pace: float

    llm_base_url: str
    llm_model: str
    llm_fallback_base_url: str
    llm_fallback_model: str
    llm_reasoning_effort: str | None
    llm_max_tokens: int

    default_language: str
    cache_dir: Path
    fixtures_dir: Path
    minimum_wages_path: Path
    data_dir: Path
    public_base_url: str
    database_url: str
    supabase_url: str
    supabase_publishable_key: str
    supabase_jwt_secret: str
    auth_mode: str
    signing_secret: str


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    effort = os.getenv("LLM_REASONING_EFFORT", "low").strip()
    llm_base = os.getenv("SARVAM_LLM_BASE_URL", "https://api.sarvam.ai/v1")
    return Settings(
        mock=_bool("MOCK", False),
        sarvam_api_key=os.getenv("SARVAM_API_KEY", ""),
        sarvam_base_url=os.getenv("SARVAM_BASE_URL", "https://api.sarvam.ai").rstrip("/"),
        stt_model=os.getenv("STT_MODEL", "saaras:v4"),
        stt_mode=os.getenv("STT_MODE", "codemix"),
        tts_model=os.getenv("TTS_MODEL", "bulbul:v3"),
        tts_speaker=os.getenv("TTS_SPEAKER", "shubh"),
        tts_sample_rate=int(os.getenv("TTS_SAMPLE_RATE", "22050")),
        tts_pace=float(os.getenv("TTS_PACE", "0.9")),
        llm_base_url=llm_base,
        llm_model=os.getenv("LLM_MODEL", "sarvam-105b"),
        llm_fallback_base_url=os.getenv("LLM_FALLBACK_BASE_URL", llm_base),
        llm_fallback_model=os.getenv("LLM_FALLBACK_MODEL", ""),
        llm_reasoning_effort=None if effort.lower() in {"", "null", "off"} else effort,
        llm_max_tokens=int(os.getenv("LLM_MAX_TOKENS", "4096")),
        default_language=os.getenv("DEFAULT_LANGUAGE", "hi"),
        cache_dir=Path(os.getenv("CACHE_DIR", BACKEND_DIR / ".cache")),
        fixtures_dir=Path(os.getenv("FIXTURES_DIR", BACKEND_DIR / "fixtures")),
        minimum_wages_path=Path(os.getenv("MINIMUM_WAGES_PATH", BACKEND_DIR / "minimum_wages.json")),
        data_dir=Path(os.getenv("DATA_DIR", BACKEND_DIR / "data")),
        public_base_url=os.getenv("PUBLIC_BASE_URL", "").rstrip("/"),
        database_url=os.getenv("DATABASE_URL", "").strip(),
        # keep only https://<ref>.supabase.co even if a /rest/v1/ or /auth/v1 URL was pasted
        supabase_url=re.sub(r"(\.supabase\.co)/.*$", r"\1", os.getenv("SUPABASE_URL", "").strip()).rstrip("/"),
        supabase_publishable_key=os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip(),
        supabase_jwt_secret=os.getenv("SUPABASE_JWT_SECRET", "").strip(),
        auth_mode=os.getenv("AUTH_MODE", "off").strip().lower(),
        signing_secret=(os.getenv("SIGNING_SECRET") or os.getenv("CHECK_TOKEN") or "").strip(),
    )


def require_api_key() -> str:
    s = get_settings()
    if not s.sarvam_api_key:
        raise RuntimeError("SARVAM_API_KEY is not set. Put it in backend/.env, or run with MOCK=true.")
    return s.sarvam_api_key
