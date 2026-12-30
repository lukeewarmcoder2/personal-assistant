# app/core/llm.py
# LLM decision layer — supports Gemini (Function Calling) and Claude (Tool Use)

import time
import logging
import asyncio
import functools
import hashlib
import json
import re
from typing import Dict, Any, Optional
from collections import OrderedDict

from app.core.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    ANTHROPIC_API_KEY,
    CLAUDE_MODEL,
    LLM_PROVIDER,
    LLM_MAX_RETRIES,
    LLM_CACHE_TTL,
    LLM_CACHE_MAX_SIZE,
)
from app.core.memory import get_short_term

logger = logging.getLogger(__name__)


# =========================================================
# SDK IMPORTS
# =========================================================

# Gemini (new SDK)
try:
    from google import genai
    from google.genai import types
    HAS_GEMINI = True
except ImportError:
    HAS_GEMINI = False

# Claude (Anthropic)
try:
    import anthropic
    HAS_CLAUDE = True
except ImportError:
    HAS_CLAUDE = False


# =========================================================
# SHARED TOOL DEFINITIONS
# =========================================================

TOOL_DEFS = [
    {"name": "time", "description": "Return the current system time.", "params": {}},
    {"name": "date", "description": "Return today's date.", "params": {}},
    {"name": "day", "description": "Return the current day of the week.", "params": {}},
    {"name": "greet", "description": "Greet the user with a time-appropriate greeting.", "params": {}},
    {"name": "open_youtube", "description": "Open YouTube in the user's browser.", "params": {}},
    {
        "name": "search",
        "description": "Search the web for a given query.",
        "params": {"query": {"type": "string", "description": "The search query.", "required": True}},
    },
    {
        "name": "wikipedia",
        "description": "Look up a topic on Wikipedia and return a summary.",
        "params": {"query": {"type": "string", "description": "The topic to look up.", "required": True}},
    },
    {
        "name": "calculate",
        "description": "Evaluate a mathematical expression.",
        "params": {"expression": {"type": "string", "description": "Math expression, e.g. '2 + 3 * 4'.", "required": True}},
    },
    {
        "name": "note",
        "description": "Save a text note for the user.",
        "params": {"text": {"type": "string", "description": "The note text.", "required": True}},
    },
    {"name": "screenshot", "description": "Take a screenshot of the screen.", "params": {}},
    {"name": "joke", "description": "Tell the user a joke.", "params": {}},
    {
        "name": "open_website",
        "description": "Open a website or URL in the browser.",
        "params": {"url": {"type": "string", "description": "URL or website name.", "required": True}},
    },
    {
        "name": "weather",
        "description": "Get the current weather for a city.",
        "params": {"city": {"type": "string", "description": "City name.", "required": True}},
    },
    {
        "name": "reminder",
        "description": "Set a reminder for the user.",
        "params": {
            "text": {"type": "string", "description": "What to remind about.", "required": True},
            "minutes": {"type": "integer", "description": "Minutes from now (default 5).", "required": False},
        },
    },
]


# =========================================================
# GEMINI TOOL DECLARATIONS
# =========================================================

def _build_gemini_tools() -> list:
    """Convert shared tool defs to Gemini function declarations."""
    if not HAS_GEMINI:
        return []

    declarations = []
    for t in TOOL_DEFS:
        props = {}
        required = []
        for pname, pinfo in t["params"].items():
            gtype = types.Type.STRING if pinfo["type"] == "string" else types.Type.INTEGER
            props[pname] = types.Schema(type=gtype, description=pinfo["description"])
            if pinfo.get("required"):
                required.append(pname)

        declarations.append(
            types.FunctionDeclaration(
                name=t["name"],
                description=t["description"],
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties=props,
                    **({"required": required} if required else {}),
                ),
            )
        )

    return [types.Tool(function_declarations=declarations)]


# =========================================================
# CLAUDE TOOL DECLARATIONS
# =========================================================

def _build_claude_tools() -> list:
    """Convert shared tool defs to Claude/Anthropic tool format."""
    tools = []
    for t in TOOL_DEFS:
        props = {}
        required = []
        for pname, pinfo in t["params"].items():
            props[pname] = {
                "type": pinfo["type"],
                "description": pinfo["description"],
            }
            if pinfo.get("required"):
                required.append(pname)

        tools.append({
            "name": t["name"],
            "description": t["description"],
            "input_schema": {
                "type": "object",
                "properties": props,
                "required": required,
            },
        })
    return tools


# =========================================================
# BOUNDED LRU CACHE
# =========================================================

class _LRUCache:
    """Simple bounded LRU cache for LLM responses."""

    def __init__(self, max_size: int = LLM_CACHE_MAX_SIZE, ttl: int = LLM_CACHE_TTL):
        self._store: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        self._max_size = max_size
        self._ttl = ttl

    def _key(self, message: str, session_id: str, context: str) -> str:
        base = f"{session_id}:{message}:{context}"
        return hashlib.md5(base.encode()).hexdigest()

    def get(self, message: str, session_id: str, context: str) -> Optional[Dict[str, Any]]:
        key = self._key(message, session_id, context)
        entry = self._store.get(key)
        if entry and (time.time() - entry["ts"] < self._ttl):
            self._store.move_to_end(key)
            logger.info("Using cached LLM response")
            return entry["data"]
        if entry:
            del self._store[key]
        return None

    def put(self, message: str, session_id: str, context: str, data: Dict[str, Any]):
        key = self._key(message, session_id, context)
        self._store[key] = {"data": data, "ts": time.time()}
        self._store.move_to_end(key)
        while len(self._store) > self._max_size:
            self._store.popitem(last=False)


_cache = _LRUCache()


# =========================================================
# SYSTEM INSTRUCTION
# =========================================================

SYSTEM_INSTRUCTION = (
    "You are Jarvis, an intelligent AI personal assistant. "
    "You are helpful, concise, and friendly. "
    "When the user asks you to perform an action (open a site, search, get the time, "
    "take a screenshot, etc.), use the appropriate tool. "
    "For general conversation, respond directly without calling any tool. "
    "Always be concise and natural."
)


# =========================================================
# DECISION ENGINE
# =========================================================

def _get_active_provider() -> str:
    """Determine which LLM provider to use based on config and availability."""
    provider = LLM_PROVIDER.lower()

    if provider == "claude" and HAS_CLAUDE and ANTHROPIC_API_KEY:
        return "claude"
    if provider == "gemini" and HAS_GEMINI and GEMINI_API_KEY:
        return "gemini"

    # Fallback: use whichever is available
    if HAS_GEMINI and GEMINI_API_KEY:
        return "gemini"
    if HAS_CLAUDE and ANTHROPIC_API_KEY:
        return "claude"

    return "none"


async def decide(message: str, session_id: str = "default") -> Dict[str, Any]:
    """
    Use the configured LLM to decide whether to call a tool or respond with text.
    Supports both Gemini and Claude providers.
    """
    provider = _get_active_provider()

    if provider == "none":
        logger.warning("No AI service configured — set GEMINI_API_KEY or ANTHROPIC_API_KEY")
        return {
            "intent": "chat",
            "response": "No AI service configured. Set GEMINI_API_KEY or ANTHROPIC_API_KEY in .env.",
        }

    # Build conversation context from memory
    history = get_short_term(session_id, limit=10)
    context = "\n".join(
        [f"User: {h['user']}\nAssistant: {h['assistant']}" for h in history]
    ) if history else ""

    # Cache check
    cached = _cache.get(message, session_id, context)
    if cached:
        return cached

    # Route to the appropriate provider
    if provider == "claude":
        return await _decide_claude(message, session_id, context)
    else:
        return await _decide_gemini(message, session_id, context)


# =========================================================
# GEMINI PROVIDER
# =========================================================

async def _decide_gemini(
    message: str, session_id: str, context: str
) -> Dict[str, Any]:
    """Use Google Gemini with native function calling."""

    tools = _build_gemini_tools()
    contents = []

    if context:
        contents.append(f"[Previous conversation]\n{context}\n\n")
    contents.append(message)

    for attempt in range(LLM_MAX_RETRIES):
        try:
            client = genai.Client(api_key=GEMINI_API_KEY)
            _generate = functools.partial(
                client.models.generate_content,
                model=GEMINI_MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    tools=tools,
                    system_instruction=SYSTEM_INSTRUCTION,
                ),
            )
            response = await asyncio.get_running_loop().run_in_executor(
                None, _generate
            )

            candidate = response.candidates[0] if response.candidates else None
            if candidate and candidate.content and candidate.content.parts:
                for part in candidate.content.parts:
                    if part.function_call:
                        fc = part.function_call
                        args = dict(fc.args) if fc.args else {}
                        tool_arg = _extract_tool_arg(fc.name, args)
                        result = {
                            "intent": "tool",
                            "tool": fc.name,
                            "args": tool_arg,
                            "response": None,
                        }
                        _cache.put(message, session_id, context, result)
                        return result

                text = response.text.strip() if response.text else ""
                result = {"intent": "chat", "response": text or "I'm not sure how to help with that."}
                _cache.put(message, session_id, context, result)
                return result

            return {"intent": "chat", "response": "I couldn't process that request."}

        except Exception as e:
            logger.error(f"Gemini attempt {attempt + 1} failed: {e}")
            if attempt == LLM_MAX_RETRIES - 1:
                return {"intent": "chat", "response": "I'm having trouble processing your request right now."}
            await asyncio.sleep(0.5 * (2 ** attempt))

    return {"intent": "chat", "response": "Something went wrong while thinking."}


# =========================================================
# CLAUDE PROVIDER
# =========================================================

async def _decide_claude(
    message: str, session_id: str, context: str
) -> Dict[str, Any]:
    """Use Anthropic Claude with native tool use."""

    tools = _build_claude_tools()

    # Build messages list
    messages = []
    if context:
        messages.append({
            "role": "user",
            "content": f"[Previous conversation for context]\n{context}",
        })
        messages.append({
            "role": "assistant",
            "content": "Understood, I have the conversation context.",
        })
    messages.append({"role": "user", "content": message})

    for attempt in range(LLM_MAX_RETRIES):
        try:
            client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

            def _call_claude():
                return client.messages.create(
                    model=CLAUDE_MODEL,
                    max_tokens=1024,
                    system=SYSTEM_INSTRUCTION,
                    tools=tools,
                    messages=messages,
                )

            response = await asyncio.get_running_loop().run_in_executor(
                None, _call_claude
            )

            # Check for tool use in response
            for block in response.content:
                if block.type == "tool_use":
                    args = block.input or {}
                    tool_arg = _extract_tool_arg(block.name, args)
                    result = {
                        "intent": "tool",
                        "tool": block.name,
                        "args": tool_arg,
                        "response": None,
                    }
                    _cache.put(message, session_id, context, result)
                    return result

            # Extract text response
            text_parts = [b.text for b in response.content if b.type == "text"]
            text = " ".join(text_parts).strip()
            result = {"intent": "chat", "response": text or "I'm not sure how to help with that."}
            _cache.put(message, session_id, context, result)
            return result

        except Exception as e:
            logger.error(f"Claude attempt {attempt + 1} failed: {e}")
            if attempt == LLM_MAX_RETRIES - 1:
                return {"intent": "chat", "response": "I'm having trouble processing your request right now."}
            await asyncio.sleep(0.5 * (2 ** attempt))

    return {"intent": "chat", "response": "Something went wrong while thinking."}


# =========================================================
# HELPERS
# =========================================================

def _extract_tool_arg(tool_name: str, args: dict) -> Optional[str]:
    """
    Extract the primary argument string from function call args.
    Maps structured args back to the simple string our tool functions expect.
    """
    if not args:
        return None

    param_map = {
        "search": "query",
        "wikipedia": "query",
        "calculate": "expression",
        "note": "text",
        "open_website": "url",
        "weather": "city",
        "reminder": "text",
    }

    primary_key = param_map.get(tool_name)
    if primary_key and primary_key in args:
        if tool_name == "reminder":
            minutes = args.get("minutes", 5)
            return f"{args[primary_key]}|{minutes}"
        return str(args[primary_key])

    for v in args.values():
        return str(v)
    return None
