# app/core/router.py
# Central brain router: LLM decision → tool execution → response

import logging
from typing import Dict, Any
from app.core.llm import decide
from app.tools.system import TOOL_REGISTRY

logger = logging.getLogger(__name__)


async def handle_message(
    message: str,
    session_id: str = "default",
) -> Dict[str, Any]:
    """
    Main message handler: execute tools driven exclusively by LLM.
    Handles typos natively via Gemini/Claude.
    """
    logger.info(f"Handling message for {session_id}: {message[:100]}...")

    # LLM decision making (passes session_id for memory context)
    decision = await decide(message, session_id=session_id)

    if decision.get("intent") == "tool":
        tool_name = decision.get("tool")
        tool_args = decision.get("args")
        if tool_name in TOOL_REGISTRY:
            try:
                tool_func = TOOL_REGISTRY[tool_name]
                result = await tool_func(tool_args)
                return {
                    "type": "tool",
                    "tool": tool_name,
                    "result": result,
                    "response": result.get("message", f"Done — {tool_name}"),
                }
            except Exception as e:
                logger.error(f"Tool execution failed: {e}")
                return {
                    "type": "chat",
                    "response": f"Sorry, I couldn't execute the {tool_name} tool.",
                }
        else:
            return {
                "type": "chat",
                "response": f"I don't have access to the {tool_name} tool.",
            }

    # Default to chat response
    return {
        "type": "chat",
        "response": decision.get("response", "I'm not sure how to help with that."),
    }
