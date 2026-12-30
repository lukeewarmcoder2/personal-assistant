# 🧠 Jarvis AI Assistant

> An intelligent personal assistant backend powered by **Google Gemini** and **Anthropic Claude** — with dual UI, voice I/O, persistent memory, and a secure multi-user auth system.

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 📌 Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Setup & Installation](#setup--installation)
- [Configuration](#configuration)
- [API Reference](#api-reference)
- [Authentication](#authentication)
- [Available Tools](#available-tools)
- [Memory System](#memory-system)
- [LLM Providers](#llm-providers)
- [Security](#security)
- [Running the App](#running-the-app)
- [Testing](#testing)
- [UI Interfaces](#ui-interfaces)

---

## Overview

Jarvis is a production-grade AI assistant backend built on **FastAPI**. It uses an LLM (Gemini or Claude) as a *decision engine* — the model decides whether a user's message should trigger a deterministic tool (search, weather, calculator, etc.) or be answered directly as a chat response.

Key design decisions:
- **LLM as router, not executor** — tool execution is deterministic Python; the LLM only classifies intent and extracts args.
- **Provider-agnostic** — swap between Gemini and Claude via a single `.env` variable.
- **Dual interface** — exposes both a REST API (web UI) and a standalone Tkinter desktop GUI.
- **Per-user memory isolation** — short-term and long-term memory are scoped to `username_session_id`.

---

## Architecture

```
User Input (Web UI / Desktop GUI / API)
        │
        ▼
   FastAPI Router
        │
   ┌────▼────────────┐
   │  Auth Middleware │  ← Bearer Token / API Key
   │  Rate Limiter   │  ← 20 req/min per IP
   └────┬────────────┘
        │
   ┌────▼────────────┐
   │  core/router.py  │  handle_message()
   └────┬────────────┘
        │
   ┌────▼────────────┐       ┌──────────────┐
   │   core/llm.py   │──────▶│  Gemini API  │
   │  (decide intent)│       │  Claude API  │
   └────┬────────────┘       └──────────────┘
        │
   intent == "tool"?
     ├── YES → tools/system.py → TOOL_REGISTRY[tool_name](args)
     └── NO  → return LLM chat response
        │
   ┌────▼────────────┐
   │  core/memory.py  │  ← Add to short-term memory
   └─────────────────┘
```

---

## Features

- **Multi-provider LLM** — Gemini 2.0 Flash and Claude Sonnet with automatic failover
- **Function/Tool Calling** — Native function calling on both Gemini and Claude SDKs
- **15+ Built-in Tools** — time, weather, search, Wikipedia, calculator, notes, reminders, screenshots, and more
- **Persistent Memory** — Short-term (per-session, ring buffer) + Long-term (key-value, JSON-backed)
- **LRU Response Cache** — MD5-keyed, TTL-aware cache to deduplicate identical LLM queries
- **Voice I/O** — STT via Google Speech Recognition, TTS via pyttsx3 (non-blocking, thread-safe)
- **JWT-style Session Auth** — PBKDF2-SHA256 hashed passwords, 7-day session tokens
- **Admin Master Key** — Bypass user auth for admin access via `X-API-Key` header
- **Rate Limiting** — In-memory sliding window, configurable per-IP limit
- **Web UI** — Single-page glassmorphism UI with Markdown rendering and auth modal
- **Desktop GUI** — Tkinter GUI with async-safe message handling and voice input
- **CORS support** — Configurable allowed origins

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend Framework | FastAPI + Uvicorn |
| LLM (Primary) | Google Gemini 2.0 Flash (`google-genai`) |
| LLM (Secondary) | Anthropic Claude Sonnet (`anthropic`) |
| Auth & Database | SQLite via `sqlite3` (stdlib) |
| Password Hashing | PBKDF2-HMAC-SHA256, 100k iterations |
| Memory Storage | JSON files (thread-safe, auto-save) |
| TTS | pyttsx3 (offline, singleton engine) |
| STT | SpeechRecognition + Google Web Speech API |
| Screenshot | `mss` (primary), `Pillow.ImageGrab` (fallback) |
| Desktop GUI | Tkinter + ttk |
| Web UI | Vanilla HTML/CSS/JS + marked.js + highlight.js |
| Validation | Pydantic v2 |

---

## Project Structure

```
jarvis/
├── app/
│   ├── api/
│   │   ├── auth.py          # /auth/register, /auth/login endpoints
│   │   ├── chat.py          # /chat/ endpoint + memory integration
│   │   └── voice.py         # /voice/listen endpoint
│   ├── core/
│   │   ├── auth_db.py       # SQLite user/session management
│   │   ├── config.py        # Centralized config (env + constants)
│   │   ├── llm.py           # LLM decision layer (Gemini + Claude)
│   │   ├── memory.py        # Short/long-term memory with auto-save
│   │   ├── router.py        # Central message handler
│   │   ├── security.py      # API key/bearer auth + rate limiting
│   │   └── speech.py        # TTS + STT engines (singleton pattern)
│   ├── tools/
│   │   └── system.py        # All tool implementations + TOOL_REGISTRY
│   └── main.py              # FastAPI app factory + route mounting
├── ui/
│   └── gui.py               # Tkinter desktop GUI
├── web/
│   └── auth_index.html      # Single-file web UI
├── data/                    # Runtime data (gitignored)
│   ├── users.db             # SQLite auth database
│   ├── short_term.json      # Session conversation history
│   ├── long_term.json       # Persistent knowledge store
│   └── notes.txt            # User notes
├── screenshots/             # Tool-captured screenshots (gitignored)
├── serve.py                 # Uvicorn entrypoint
├── main.py                  # Desktop GUI entrypoint
├── test_auth.py             # Auth flow integration tests
├── test_chat.py             # Chat endpoint smoke test
├── test_security.py         # Security & rate limit tests
└── .env                     # Secrets (gitignored)
```

---

## Setup & Installation

### Prerequisites

- Python 3.10+
- Node.js (optional, only for docx generation)
- A microphone (optional, for voice features)

### 1. Clone & create virtual environment

```bash
git clone https://github.com/lukeewarmcoder/jarvis.git
cd jarvis
python -m venv venv
source venv/bin/activate        # Linux/macOS
venv\Scripts\activate           # Windows
```

### 2. Install dependencies

```bash
pip install -r app/requirements.txt
```

> **Windows note:** If `pyaudio` fails, install via `pipwin install pyaudio` or download the wheel from [Christoph Gohlke's site](https://www.lfd.uci.edu/~gohlke/pythonlibs/).

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env with your keys
```

---

## Configuration

All config lives in `app/core/config.py` and is read from `.env`.

```env
# LLM
GEMINI_API_KEY=your_gemini_api_key
ANTHROPIC_API_KEY=your_anthropic_api_key
LLM_PROVIDER=gemini          # "gemini" or "claude"
GEMINI_MODEL=gemini-2.0-flash
CLAUDE_MODEL=claude-sonnet-4-20250514

# Server
SERVER_HOST=127.0.0.1
SERVER_PORT=8000

# Security
JARVIS_API_KEY=<your-admin-api-key>
ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:8000
RATE_LIMIT_PER_MINUTE=20
```

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | Active provider. Falls back to whichever API key is set. |
| `JARVIS_API_KEY` | *(empty)* | If empty, auth is disabled (dev mode). Set this in production. |
| `RATE_LIMIT_PER_MINUTE` | `20` | Set to `0` to disable rate limiting. |
| `ALLOWED_ORIGINS` | `*` | Comma-separated CORS origins. Use `*` only in development. |

---

## API Reference

### Base URL
```
http://127.0.0.1:8000
```

### Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/` | ❌ | Health ping |
| `GET` | `/health` | ❌ | Status + uptime |
| `POST` | `/auth/register` | ❌ | Register new user |
| `POST` | `/auth/login` | ❌ | Login, receive session token |
| `POST` | `/chat/` | ✅ | Main chat endpoint |
| `POST` | `/voice/listen` | ✅ | Server-side STT listen |
| `GET` | `/ui` | ❌ | Serve web UI |

### `POST /chat/`

**Request:**
```json
{
  "message": "What's the weather in Delhi?",
  "session_id": "optional_session_id"
}
```

**Response (tool):**
```json
{
  "type": "tool",
  "tool": "weather",
  "result": {
    "status": "ok",
    "message": "Weather in Delhi: Clear sky, 32°C, humidity 45%, wind 12 km/h",
    "data": { "city": "Delhi", "temperature": 32, ... }
  },
  "response": "Weather in Delhi: Clear sky, 32°C, humidity 45%, wind 12 km/h"
}
```

**Response (chat):**
```json
{
  "type": "chat",
  "response": "Here's a brief explanation of machine learning..."
}
```

---

## Authentication

Jarvis supports two auth modes:

### User Auth (Bearer Token)

```bash
# Register
curl -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "secure123"}'

# Login → get token
curl -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "secure123"}'

# Use token
curl -X POST http://127.0.0.1:8000/chat/ \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello Jarvis"}'
```

### Admin Key

```bash
curl -X POST http://127.0.0.1:8000/chat/ \
  -H "X-API-Key: <your-admin-api-key>" \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello Jarvis"}'
```

Sessions expire after **7 days**. Passwords are hashed with PBKDF2-HMAC-SHA256 (100,000 iterations + 16-byte salt).

---

## Available Tools

| Tool | Trigger Example | Description |
|---|---|---|
| `time` | "What time is it?" | Returns current system time |
| `date` | "What's today's date?" | Returns formatted date |
| `day` | "What day is it?" | Returns day of week |
| `greet` | "Hello" / "Hi" | Time-aware greeting |
| `search` | "Search for Python tutorials" | Opens Google + DuckDuckGo summary |
| `wikipedia` | "What is machine learning?" | Wikipedia summary via REST API |
| `calculate` | "Calculate 2 * (3 + 4)" | Safe AST-based expression evaluator |
| `weather` | "Weather in Mumbai" | Open-Meteo API (free, no key needed) |
| `open_youtube` | "Open YouTube" | Opens YouTube in browser |
| `open_website` | "Open github.com" | Opens any URL with alias support |
| `note` | "Take a note: buy groceries" | Appends timestamped note to file |
| `screenshot` | "Take a screenshot" | Captures screen via mss/Pillow |
| `joke` | "Tell me a joke" | Returns a programming joke |
| `reminder` | "Remind me to call in 10 minutes" | Background timer → note + TTS |
| `exit` | "Exit" / "Quit" | Graceful shutdown signal |

---

## Memory System

### Short-Term Memory
- Scoped per `username_session_id`
- Ring buffer — last `MAX_SHORT_TERM_PER_SESSION` (default: 50) turns
- Fed as context to each LLM call (last 10 turns)
- Persisted to `data/short_term.json` with 30s auto-save

### Long-Term Memory
- Key-value store persisted to `data/long_term.json`
- LRU eviction at `MAX_LONG_TERM_ENTRIES` (default: 1000)
- Searchable via substring match (`search_long_term(query)`)
- Thread-safe via `threading.Lock`; async wrappers available

### LLM Response Cache
- Bounded LRU cache (256 entries, 5min TTL)
- Key: `MD5(session_id + message + context)`
- Prevents duplicate LLM calls for identical inputs within the TTL window

---

## LLM Providers

The `LLM_PROVIDER` env var controls which backend is used. Both providers share identical tool definitions (`TOOL_DEFS`) with provider-specific adapters.

### Gemini (default)
- Uses `google-genai` SDK with native `FunctionDeclaration` / `Tool`
- Model: `gemini-2.0-flash`
- Context injected as a single content block

### Claude
- Uses `anthropic` SDK with native tool use blocks
- Model: `claude-sonnet-4-20250514`
- Context injected as a 2-turn `user`/`assistant` prefix

### Fallback Logic
```
LLM_PROVIDER=claude → if ANTHROPIC_API_KEY set → use Claude
                     → else fallback to Gemini if GEMINI_API_KEY set
LLM_PROVIDER=gemini → if GEMINI_API_KEY set → use Gemini
                     → else fallback to Claude if ANTHROPIC_API_KEY set
Neither key set    → return error message (no crash)
```

Retries: 3 attempts with exponential backoff (`0.5 * 2^attempt` seconds).

---

## Security

| Concern | Implementation |
|---|---|
| Password storage | PBKDF2-HMAC-SHA256, 100k iterations, 16-byte random salt |
| Session tokens | `secrets.token_hex(32)` (256-bit entropy) |
| SQL injection | Parameterized queries (`?` placeholders) throughout |
| Expression eval | Custom AST-based `_safe_eval()` — only allows `+`, `-`, `*`, `/`, `%`, `**` and numeric literals |
| Rate limiting | In-memory sliding window (60s) per IP, async-safe |
| CORS | Configurable `ALLOWED_ORIGINS`; defaults to `*` in dev only |
| Input length | Calculator expression capped at 100 chars |

> ⚠️ **Production checklist:** Set `JARVIS_API_KEY`, restrict `ALLOWED_ORIGINS`, run behind a reverse proxy (nginx/caddy), enable HTTPS, and consider replacing the in-memory rate limiter with Redis for multi-worker deployments.

---

## Running the App

### Backend (API server)

```bash
python serve.py
# or
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Web UI
Open `http://127.0.0.1:8000/ui` in your browser.
Alternatively, open `web/auth_index.html` directly.

### Desktop GUI

```bash
python main.py
```

---

## Testing

```bash
# Ensure the server is running first: python serve.py

# Auth flow (register → login → chat → token validation)
python test_auth.py

# Single chat message smoke test
python test_chat.py

# Security: no-key, invalid-key, rate limiting, expression exploit
python test_security.py
```

Expected output for all tests:
```
--- ALL TESTS PASSED ---
```

---

## UI Interfaces

### Web UI (`web/auth_index.html`)
- Glassmorphism dark theme
- Login / Register modal with tab switching
- Admin bypass via `X-API-Key`
- Markdown + syntax highlighting in bot responses (marked.js + highlight.js)
- Typing indicator, toast notifications, smooth scroll

### Desktop GUI (`ui/gui.py`)
- Tkinter with dark `#0f172a` theme
- Voice input button (async STT via background thread)
- Thread-safe UI updates via `root.after()`
- Direct call to `handle_message()` — no HTTP layer

---

## Contributing

1. Fork the repo
2. Create a feature branch: `git checkout -b feat/new-tool`
3. Add your tool to `TOOL_DEFS` in `app/core/llm.py` and implement it in `app/tools/system.py`
4. Register it in `TOOL_REGISTRY`
5. Write a test and open a PR

---

## License

MIT © [lukeewarmcoder](https://github.com/lukeewarmcoder)
