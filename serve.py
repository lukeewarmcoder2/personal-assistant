# serve.py — Launch Jarvis backend (FastAPI + Uvicorn)

import sys
from pathlib import Path

# Ensure the project root is on sys.path so `app` package resolves
root = Path(__file__).resolve().parent
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

from app.main import app  # noqa: E402

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level="info",
    )
