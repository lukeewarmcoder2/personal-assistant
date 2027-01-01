
# app/core/speech.py
# Voice input/output utilities for Jarvis (PRODUCTION OPTIMIZED)

import asyncio
import threading
import logging
from typing import Optional
import speech_recognition as sr
import pyttsx3

logger = logging.getLogger(__name__)


# =========================================================
# CONFIGURATION
# =========================================================

# TTS settings
TTS_RATE = 175
TTS_VOLUME = 0.8

# STT settings
STT_TIMEOUT = 5
STT_PHRASE_TIMEOUT = 5
AMBIENT_ADJUST_DURATION = 0.5
MAX_RETRIES = 2


# =========================================================
# TEXT TO SPEECH (TTS)
# =========================================================

class TTSEngine:
    """Thread-safe TTS engine with singleton pattern."""

    _instance: Optional['TTSEngine'] = None
    _lock = threading.Lock()

    def __new__(cls) -> 'TTSEngine':
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, '_initialized'):
            try:
                self._engine = pyttsx3.init()
                self._engine.setProperty("rate", TTS_RATE)
                self._engine.setProperty("volume", TTS_VOLUME)
                self._initialized = True
                logger.info("TTS engine initialized")
            except Exception as e:
                logger.error(f"Failed to initialize TTS engine: {e}")
                self._engine = None

    def speak(self, text: str):
        """Speak text (non-blocking)."""
        if not text or not self._engine:
            return

        def _speak_blocking():
            try:
                self._engine.say(text)
                self._engine.runAndWait()
            except Exception as e:
                logger.error(f"TTS error: {e}")

        thread = threading.Thread(target=_speak_blocking, daemon=True)
        thread.start()


# Global TTS instance
_tts_engine = TTSEngine()


def speak(text: str):
    """
    Speak text without blocking the main thread.
    Safe to call from async code.
    """
    _tts_engine.speak(text)


# =========================================================
# SPEECH TO TEXT (STT)
# =========================================================

class STTEngine:
    """Optimized STT engine with connection pooling."""

    def __init__(self):
        try:
            self._recognizer = sr.Recognizer()
            self._microphone = None
            logger.info("STT engine initialized")
        except Exception as e:
            logger.error(f"Failed to initialize STT engine: {e}")
            self._recognizer = None

    def _get_microphone(self) -> Optional[sr.Microphone]:
        """Get or create microphone instance."""
        if self._microphone is None:
            try:
                self._microphone = sr.Microphone()
            except Exception as e:
                logger.error(f"Failed to access microphone: {e}")
                return None
        return self._microphone

    async def listen(self, timeout: int = STT_TIMEOUT) -> Optional[str]:
        """
        Listen to microphone input asynchronously.
        Returns recognized text or None.
        """
        if not self._recognizer:
            return None

        microphone = self._get_microphone()
        if not microphone:
            return None

        loop = asyncio.get_running_loop()

        def _listen_blocking() -> Optional[str]:
            for attempt in range(MAX_RETRIES):
                try:
                    with microphone as source:
                        self._recognizer.adjust_for_ambient_noise(
                            source, duration=AMBIENT_ADJUST_DURATION
                        )
                        audio = self._recognizer.listen(
                            source,
                            timeout=timeout,
                            phrase_time_limit=min(timeout, STT_PHRASE_TIMEOUT)
                        )
                        text = self._recognizer.recognize_google(audio).lower().strip()
                        return text if text else None
                except sr.WaitTimeoutError:
                    logger.debug("Speech recognition timeout")
                    return None
                except sr.UnknownValueError:
                    logger.debug("Speech not recognized")
                    return None
                except sr.RequestError as e:
                    logger.error(f"Speech recognition service error: {e}")
                    if attempt < MAX_RETRIES - 1:
                        continue
                    return None
                except Exception as e:
                    logger.error(f"Unexpected STT error: {e}")
                    return None
            return None

        return await loop.run_in_executor(None, _listen_blocking)


# Global STT instance
_stt_engine = STTEngine()


async def take_command(timeout: int = STT_TIMEOUT) -> Optional[str]:
    """
    Listen to microphone input asynchronously.
    Returns recognized text or None.
    """
    return await _stt_engine.listen(timeout)
