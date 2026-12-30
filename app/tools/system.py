# app/tools/system.py
# Deterministic system tools (execution only, no decision logic)

import datetime
import webbrowser
import os
import json
import urllib.parse
import urllib.request
import re
import ast
import random
import threading
from pathlib import Path

from app.core.config import DATA_DIR, SCREENSHOTS_DIR

try:
    import wikipedia  # optional, may be missing
except Exception:
    wikipedia = None

try:
    from app.core.speech import speak
except Exception:
    def speak(text: str):
        print(f"Speaking: {text}")


# =========================================================
# TOOL IMPLEMENTATIONS
# =========================================================

async def time_tool(args=None):
    """Return current system time."""
    now = datetime.datetime.now().strftime("%H:%M:%S")
    speak(f"The time is {now}")
    return {
        "status": "ok",
        "data": now,
        "message": f"The current time is {now}",
    }


async def open_youtube_tool(args=None):
    """Open YouTube in default browser."""
    speak("Opening YouTube")
    webbrowser.open("https://www.youtube.com")
    return {
        "status": "ok",
        "message": "Opened YouTube",
    }


async def search_tool(query: str | None):
    """Search Google for a query."""
    if not query:
        return {
            "status": "error",
            "message": "Missing search query"
        }

    speak(f"Searching for {query}")
    webbrowser.open(f"https://www.google.com/search?q={urllib.parse.quote(query)}")

    # Try to fetch an instant answer summary (DuckDuckGo)
    summary = None
    try:
        ddg_url = f"https://api.duckduckgo.com/?q={urllib.parse.quote(query)}&format=json&no_html=1"
        with urllib.request.urlopen(ddg_url, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        summary = data.get("AbstractText") or data.get("Heading")
        if summary:
            speak(summary)
    except Exception:
        pass

    return {
        "status": "ok",
        "query": query,
        "message": summary or f"Searching for '{query}'...",
        **({} if not summary else {"summary": summary}),
    }


async def wikipedia_tool(query: str | None):
    if not query:
        return {"status": "error", "message": "Missing topic"}
    q = query.strip()
    ql = q.lower()
    aliases = {
        "ai": "Artificial intelligence",
        "a.i": "Artificial intelligence",
        "a.i.": "Artificial intelligence",
        "ml": "Machine learning",
        "dl": "Deep learning",
        "ai agent": "Intelligent agent",
        "ai agents": "Intelligent agent",
        "agents": "Intelligent agent",
    }
    title_hint = aliases.get(ql, q)

    def get_json(url: str):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Jarvis/2.0 (+localhost)",
                "Accept": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=7) as resp:
            return json.loads(resp.read().decode("utf-8"))

    # Try python-wikipedia with search (handles ambiguous queries)
    try:
        _w = wikipedia if wikipedia is not None else __import__("wikipedia")
        try:
            _w.set_lang("en")
        except Exception:
            pass
        results = _w.search(title_hint, results=1)
        if results:
            top = results[0]
            summary = _w.summary(top, sentences=2)
            speak(summary)
            return {"status": "ok", "summary": summary, "message": summary}
    except Exception:
        pass

    # Try REST summary directly
    try:
        encoded = urllib.parse.quote(title_hint.replace(" ", "_"))
        data = get_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{encoded}")
        summary = data.get("extract") or data.get("description") or ""
        if summary:
            speak(summary)
            return {"status": "ok", "summary": summary, "message": summary}
    except Exception:
        pass

    # Use search API to find best title then fetch summary
    try:
        sdata = get_json(
            f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(title_hint)}&srlimit=1&format=json"
        )
        items = (sdata.get("query", {}).get("search") or [])
        if items:
            best = items[0].get("title")
            if best:
                encoded2 = urllib.parse.quote(str(best).replace(" ", "_"))
                data2 = get_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{encoded2}")
                summary2 = data2.get("extract") or data2.get("description") or ""
                if summary2:
                    speak(summary2)
                    return {"status": "ok", "summary": summary2, "message": summary2}
    except Exception:
        pass

    return {"status": "error", "message": "No information found"}


def _safe_eval(expr: str):
    tree = ast.parse(expr, mode="eval")
    def eval_node(node):
        if isinstance(node, ast.Expression):
            return eval_node(node.body)
        if isinstance(node, ast.BinOp):
            left = eval_node(node.left)
            right = eval_node(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
            if isinstance(node.op, ast.Mod):
                return left % right
            if isinstance(node.op, ast.Pow):
                return left ** right
            raise ValueError("Unsupported operator")
        if isinstance(node, ast.UnaryOp):
            operand = eval_node(node.operand)
            if isinstance(node.op, ast.UAdd):
                return +operand
            if isinstance(node.op, ast.USub):
                return -operand
            raise ValueError("Unsupported unary operator")
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        raise ValueError("Unsupported expression")
    return eval_node(tree)


async def greet_tool(args=None):
    hour = datetime.datetime.now().hour
    if 0 <= hour < 12:
        text = "Good Morning!"
    elif 12 <= hour < 18:
        text = "Good Afternoon!"
    else:
        text = "Good Evening!"
    speak(text)
    return {"status": "ok", "message": text}


async def date_tool(args=None):
    today = datetime.date.today()
    text = today.strftime("%A, %B %d, %Y")
    speak(f"Today's date is {text}")
    return {"status": "ok", "data": text, "message": f"Today's date is {text}"}


async def day_tool(args=None):
    name = datetime.datetime.now().strftime("%A")
    speak(f"Today is {name}")
    return {"status": "ok", "data": name, "message": f"Today is {name}"}


async def calculate_tool(expr: str | None):
    if not expr:
        return {"status": "error", "message": "Missing expression"}
    if len(expr) > 100:
        return {"status": "error", "message": "Expression too long (security limit)"}
    try:
        expr_clean = re.sub(r"[^0-9\.\+\-\*\/\%\(\)\s]", "", expr)
        result = _safe_eval(expr_clean)
        speak(f"The result is {result}")
        return {"status": "ok", "data": result, "message": f"The result is {result}"}
    except Exception:
        return {"status": "error", "message": "Invalid expression"}


async def joke_tool(args=None):
    jokes = [
        "Why do programmers prefer dark mode? Because light attracts bugs.",
        "I told my computer I needed a break, and it said: 'No problem, I'll go to sleep.'",
        "There are 10 kinds of people: those who understand binary and those who don't.",
        "I would tell you a UDP joke, but you might not get it.",
        "Why do Java developers wear glasses? Because they don't C#.",
        "A SQL query walks into a bar, walks up to two tables and asks: 'Can I JOIN you?'",
    ]
    text = random.choice(jokes)
    speak(text)
    return {"status": "ok", "message": text}


async def open_website_tool(url: str | None):
    if not url:
        return {"status": "error", "message": "Missing website"}
    u = url.strip().strip('"').strip("'")
    aliases = {
        "google": "https://www.google.com",
        "youtube": "https://www.youtube.com",
        "facebook": "https://www.facebook.com",
        "instagram": "https://www.instagram.com",
        "twitter": "https://x.com",
        "x": "https://x.com",
        "github": "https://github.com",
        "wikipedia": "https://www.wikipedia.org",
        "reddit": "https://www.reddit.com",
        "linkedin": "https://www.linkedin.com",
        "chatgpt": "https://chat.openai.com",
        "gmail": "https://mail.google.com",
    }
    if u.lower() in aliases:
        u = aliases[u.lower()]
    if not re.search(r"://", u):
        if "." in u:
            u = "https://" + u
        else:
            webbrowser.open(f"https://www.google.com/search?q={urllib.parse.quote(url)}")
            speak(f"Searching for {url}")
            return {"status": "ok", "query": url, "message": f"Searching for {url}"}
    webbrowser.open(u)
    speak("Opening website")
    return {"status": "ok", "url": u, "message": f"Opened {u}"}


async def note_tool(text: str | None):
    if not text:
        return {"status": "error", "message": "Missing note text"}
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    path = DATA_DIR / "notes.txt"
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {text}\n")
        speak("Noted")
        return {"status": "ok", "path": str(path), "message": f"Note saved: {text}"}
    except Exception:
        return {"status": "error", "message": "Failed to save note"}


async def exit_tool(args=None):
    text = "Goodbye."
    speak(text)
    return {"status": "ok", "message": text, "action": "exit"}


async def screenshot_tool(args=None):
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    path = str(SCREENSHOTS_DIR / f"screenshot-{ts}.png")
    try:
        import mss
        with mss.mss() as sct:
            sct.shot(output=path)
        speak("Screenshot taken")
        return {"status": "ok", "path": path, "message": "Screenshot taken"}
    except Exception:
        try:
            from PIL import ImageGrab
            img = ImageGrab.grab()
            img.save(path)
            speak("Screenshot taken")
            return {"status": "ok", "path": path, "message": "Screenshot taken"}
        except Exception:
            return {"status": "needs_setup", "message": "Install Pillow or mss to enable screenshots"}


async def close_tab_tool(args=None):
    speak("Closing tab")
    return {"status": "ok", "action": "close_tab", "message": "Tab close requested"}


# =========================================================
# NEW TOOLS
# =========================================================

async def weather_tool(city: str | None):
    """Get current weather for a city using the free Open-Meteo API."""
    if not city:
        return {"status": "error", "message": "Please specify a city"}

    try:
        # Step 1: Geocode the city name
        geo_url = (
            f"https://geocoding-api.open-meteo.com/v1/search"
            f"?name={urllib.parse.quote(city)}&count=1&language=en"
        )
        with urllib.request.urlopen(geo_url, timeout=7) as resp:
            geo_data = json.loads(resp.read().decode("utf-8"))

        results = geo_data.get("results")
        if not results:
            return {"status": "error", "message": f"Couldn't find city: {city}"}

        lat = results[0]["latitude"]
        lon = results[0]["longitude"]
        resolved_name = results[0].get("name", city)

        # Step 2: Fetch current weather
        weather_url = (
            f"https://api.open-meteo.com/v1/forecast"
            f"?latitude={lat}&longitude={lon}"
            f"&current=temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code"
            f"&temperature_unit=celsius"
        )
        with urllib.request.urlopen(weather_url, timeout=7) as resp:
            weather_data = json.loads(resp.read().decode("utf-8"))

        current = weather_data.get("current", {})
        temp = current.get("temperature_2m", "?")
        humidity = current.get("relative_humidity_2m", "?")
        wind = current.get("wind_speed_10m", "?")
        code = current.get("weather_code", -1)

        # Map weather codes to descriptions
        weather_desc = _weather_code_to_text(code)

        text = (
            f"Weather in {resolved_name}: {weather_desc}, "
            f"{temp}°C, humidity {humidity}%, wind {wind} km/h"
        )
        speak(text)
        return {
            "status": "ok",
            "message": text,
            "data": {
                "city": resolved_name,
                "temperature": temp,
                "humidity": humidity,
                "wind_speed": wind,
                "description": weather_desc,
            },
        }
    except Exception as e:
        return {"status": "error", "message": f"Failed to fetch weather: {e}"}


def _weather_code_to_text(code: int) -> str:
    """Convert WMO weather codes to human-readable text."""
    codes = {
        0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy",
        3: "Overcast", 45: "Foggy", 48: "Rime fog",
        51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
        61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
        71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow",
        80: "Slight rain showers", 81: "Moderate rain showers",
        82: "Violent rain showers", 95: "Thunderstorm",
        96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail",
    }
    return codes.get(code, "Unknown conditions")


async def reminder_tool(text: str | None):
    """Set a reminder that saves to notes after a delay."""
    if not text:
        return {"status": "error", "message": "Please specify what to remind you about"}

    # Parse minutes from pipe-separated format: "text|minutes"
    minutes = 5
    reminder_text = text
    if "|" in text:
        parts = text.rsplit("|", 1)
        reminder_text = parts[0].strip()
        try:
            minutes = int(parts[1].strip())
        except ValueError:
            pass

    def _fire_reminder():
        """Runs in background thread after delay."""
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            path = DATA_DIR / "notes.txt"
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"[{ts}] ⏰ REMINDER: {reminder_text}\n")
            speak(f"Reminder: {reminder_text}")
        except Exception:
            pass

    timer = threading.Timer(minutes * 60, _fire_reminder)
    timer.daemon = True
    timer.start()

    msg = f"Reminder set: '{reminder_text}' in {minutes} minute(s)"
    speak(msg)
    return {"status": "ok", "message": msg}


# =========================================================
# TOOL REGISTRY
# =========================================================

TOOL_REGISTRY = {
    "greet": greet_tool,
    "date": date_tool,
    "day": day_tool,
    "time": time_tool,
    "calculate": calculate_tool,
    "joke": joke_tool,
    "open_website": open_website_tool,
    "open_youtube": open_youtube_tool,
    "search": search_tool,
    "wikipedia": wikipedia_tool,
    "screenshot": screenshot_tool,
    "close_tab": close_tab_tool,
    "exit": exit_tool,
    "note": note_tool,
    "weather": weather_tool,
    "reminder": reminder_tool,
}


# =========================================================
# QUICK TOOL MATCH (fast local matching)
# =========================================================

def quick_tool_match(query: str) -> tuple[str | None, str | None]:
    """
    Fast local tool matching without LLM.
    Returns (tool_name, args) or (None, None)
    """
    query_lower = query.lower()

    if any(g in query_lower.split() for g in ["hi", "hello"]) or "hey jarvis" in query_lower:
        return "greet", None
    if "date" in query_lower:
        return "date", None
    if "day of the week" in query_lower or "what day" in query_lower:
        return "day", None
    if "time" in query_lower:
        return "time", None
    elif "youtube" in query_lower or "open youtube" in query_lower:
        return "open_youtube", None
    elif query_lower.startswith("open "):
        arg = query.strip()[5:]
        return "open_website", arg
    elif "weather" in query_lower or "temperature" in query_lower:
        # Extract city name
        m = re.search(r"(?:weather|temperature)\s+(?:in|at|for|of)\s+(.+)", query, re.IGNORECASE)
        if m:
            return "weather", m.group(1).strip()
        # Try extracting after the keyword
        m2 = re.search(r"(?:weather|temperature)\s+(.+)", query, re.IGNORECASE)
        if m2:
            return "weather", m2.group(1).strip()
        return "weather", None
    elif any(r in query_lower for r in ["remind me", "reminder", "set a reminder"]):
        m = re.search(r"(?:remind me|reminder|set a reminder)\s+(?:to\s+|about\s+)?(.+)", query, re.IGNORECASE)
        return "reminder", (m.group(1).strip() if m else None)
    elif "search" in query_lower:
        words = query_lower.split()
        if "search" in words:
            idx = words.index("search")
            if idx + 1 < len(words):
                return "search", " ".join(words[idx+1:])
        return "search", query
    elif "wikipedia" in query_lower or "wiki" in query_lower:
        words = query_lower.split()
        if "wikipedia" in words:
            idx = words.index("wikipedia")
            if idx + 1 < len(words):
                return "wikipedia", " ".join(words[idx+1:])
        elif "wiki" in words:
            idx = words.index("wiki")
            if idx + 1 < len(words):
                return "wikipedia", " ".join(words[idx+1:])
        return "wikipedia", query
    elif query_lower.startswith("who is ") or query_lower.startswith("what is ") or query_lower.startswith("tell me about "):
        topic = re.sub(r"^(who is|what is|tell me about)\s+", "", query, flags=re.IGNORECASE).strip()
        return "wikipedia", topic if topic else query
    elif "joke" in query_lower:
        return "joke", None
    elif "calculate" in query_lower:
        m = re.search(r"calculate\s+(.+)", query_lower)
        return "calculate", m.group(1) if m else query
    elif re.fullmatch(r"[\s0-9\.\+\-\*\/\%\(\)]+", query_lower):
        return "calculate", query
    elif "note" in query_lower or "take note" in query_lower or "take notes" in query_lower or "make a note" in query_lower or "write this" in query_lower:
        m = re.search(r"(note|notes|write this)\s+(.*)", query, re.IGNORECASE)
        return "note", (m.group(2).strip() if m and m.group(2) else None)
    elif "screenshot" in query_lower:
        return "screenshot", None
    elif "close tab" in query_lower or "close browser tab" in query_lower:
        return "close_tab", None
    elif any(x in query_lower for x in ["exit", "quit", "terminate"]):
        return "exit", None

    return None, None
