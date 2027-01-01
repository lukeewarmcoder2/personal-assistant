# app/main.py
# Entry point for Jarvis backend (FastAPI)

import time
import logging

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.staticfiles import StaticFiles

from app.core.config import PROJECT_ROOT, VERSION, ALLOWED_ORIGINS
from app.api.chat import router as chat_router
from app.api.voice import router as voice_router
from app.api.auth import router as auth_router
from app.core.security import verify_api_key, check_rate_limit


# =========================================================
# LOGGING
# =========================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    datefmt="%H:%M:%S",
)

logger = logging.getLogger("jarvis")


# =========================================================
# APP SETUP
# =========================================================

_start_time = time.time()

app = FastAPI(
    title="Jarvis AI Backend",
    description="Intelligent personal assistant backend powered by Gemini",
    version=VERSION,
)

origins = [o.strip() for o in ALLOWED_ORIGINS.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =========================================================
# ROUTES
# =========================================================

# Secure the chat and voice routers with API Key and Rate Limiting
secure_dependencies = [Depends(verify_api_key), Depends(check_rate_limit)]

app.include_router(
    chat_router, 
    prefix="/chat", 
    tags=["chat"], 
    dependencies=secure_dependencies
)
app.include_router(
    voice_router, 
    prefix="/voice", 
    tags=["voice"], 
    dependencies=secure_dependencies
)
# Auth router remains publicly accessible
app.include_router(auth_router, prefix="/auth", tags=["auth"])

web_dir = PROJECT_ROOT / "web"
if web_dir.exists():
    app.mount("/static", StaticFiles(directory=str(web_dir), html=True), name="static")


@app.get("/ui")
def ui():
    index_file = web_dir / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    auth_index_file = web_dir / "auth_index.html"
    if auth_index_file.exists():
        return FileResponse(str(auth_index_file))
    return {"error": "UI not found"}


# =========================================================
# HEALTH CHECK
# =========================================================

@app.get("/")
def root():
    return {
        "status": "running",
        "message": "Jarvis backend is alive 🧠",
    }


@app.get("/health")
def health():
    uptime = time.time() - _start_time
    hours, remainder = divmod(int(uptime), 3600)
    minutes, seconds = divmod(remainder, 60)
    return {
        "status": "healthy",
        "version": VERSION,
        "uptime": f"{hours}h {minutes}m {seconds}s",
    }
