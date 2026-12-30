# app/api/chat.py
# Chat API endpoint for Jarvis

from fastapi import APIRouter, Request
from pydantic import BaseModel
from typing import Optional

from app.core.router import handle_message
from app.core.memory import add_short_term

router = APIRouter()


# =========================================================
# REQUEST / RESPONSE SCHEMAS
# =========================================================

class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


class ChatResponse(BaseModel):
    type: str
    response: Optional[str] = None
    tool: Optional[str] = None
    result: Optional[dict] = None


# =========================================================
# CHAT ENDPOINT
# =========================================================

@router.post("/", response_model=ChatResponse)
async def chat(req: ChatRequest, request: Request):
    """
    Main chat endpoint.
    Accepts a message, routes it through Jarvis,
    returns structured response.
    """
    
    # Isolate memory per user
    username = getattr(request.state, "username", "anonymous")
    isolated_session_id = f"{username}_{req.session_id}"

    result = await handle_message(req.message, session_id=isolated_session_id)

    # Store conversation in short-term memory (both chat and tool responses)
    response_text = result.get("response", "")
    if result.get("type") == "tool":
        tool_name = result.get("tool", "unknown")
        memory_text = f"[Used tool: {tool_name}] {response_text}"
    else:
        memory_text = response_text

    if memory_text:
        add_short_term(
            session_id=isolated_session_id,
            user=req.message,
            assistant=memory_text,
        )

    return result
