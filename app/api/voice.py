# app/api/voice.py
# Voice API endpoint for server-side listening

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional

from app.core.speech import take_command

router = APIRouter()


class VoiceRequest(BaseModel):
    timeout: int = 5


class VoiceResponse(BaseModel):
    status: str
    text: Optional[str] = None
    message: Optional[str] = None


@router.post("/listen", response_model=VoiceResponse)
async def listen(req: VoiceRequest):
    text = await take_command(timeout=req.timeout)
    if text:
        return {"status": "ok", "text": text}
    return {"status": "error", "message": "No speech recognized or microphone unavailable"}
