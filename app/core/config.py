# app/core/config.py
# Centralized configuration for Jarvis

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# =========================================================
# PATHS
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # d:\jarvis
DATA_DIR = PROJECT_ROOT / "data"
SCREENSHOTS_DIR = PROJECT_ROOT / "screenshots"

# =========================================================
# GEMINI / LLM
# =========================================================

GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL: str = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-20250514")

# Which LLM provider to use: "gemini" or "claude"
LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "gemini")

LLM_MAX_RETRIES: int = 3
LLM_CACHE_TTL: int = 300        # seconds
LLM_CACHE_MAX_SIZE: int = 256   # max cached responses

# =========================================================
# MEMORY
# =========================================================

MAX_SHORT_TERM_PER_SESSION: int = 50
MAX_LONG_TERM_ENTRIES: int = 1000
AUTO_SAVE_INTERVAL: int = 30    # seconds

# =========================================================
# SPEECH
# =========================================================

TTS_RATE: int = 175
TTS_VOLUME: float = 0.8
STT_TIMEOUT: int = 5
STT_PHRASE_TIMEOUT: int = 5
AMBIENT_ADJUST_DURATION: float = 0.5
STT_MAX_RETRIES: int = 2

# =========================================================
# SERVER & SECURITY
# =========================================================

SERVER_HOST: str = os.getenv("SERVER_HOST", "127.0.0.1")
SERVER_PORT: int = int(os.getenv("SERVER_PORT", "8000"))
VERSION: str = "2.0.0"

# Security
JARVIS_API_KEY: str = os.getenv("JARVIS_API_KEY", "")
ALLOWED_ORIGINS: str = os.getenv("ALLOWED_ORIGINS", "*")
RATE_LIMIT_PER_MINUTE: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "20"))
