"""
voice/tts.py
=============
Text-to-speech using Piper TTS.

WHAT IS PIPER TTS:
  A fast, local neural text-to-speech system.
  Produces natural-sounding speech entirely offline.
  Developed by Rhasspy (home automation community).

  Models are small (~50-100MB) and run fast on CPU.
  Many voices available: English, Spanish, French, German, etc.

HOW PIPER WORKS:
  1. Text → phonemes (pronunciation units)
  2. Phonemes → mel spectrogram (visual representation of audio)
  3. Mel spectrogram → audio waveform (via vocoder)
  4. Audio waveform → WAV file or audio stream

INSTALLATION:
  pip install piper-tts
  # Then download a voice model:
  # python -m piper --download-dir ./voices en_US-lessac-medium

VOICE MODELS:
  en_US-lessac-medium  ← good quality, natural American English
  en_US-ryan-high      ← high quality, slightly slower
  en_GB-alan-medium    ← British English

FALLBACK:
  If Piper is not installed, we fall back to pyttsx3 (simpler, built-in voices).
  pyttsx3 uses the OS's built-in TTS engine:
    Windows: SAPI5 (Microsoft voices)
    Linux:   espeak
    macOS:   NSSpeechSynthesizer
"""

import io
import os
import platform
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Dict, Any, Optional

from config.settings import settings
from debug.logger import console_log


# Default Piper voice model path
VOICES_DIR = settings.data_dir / "voices"
DEFAULT_VOICE = "en_US-lessac-medium"


class TextToSpeech:
    """
    Text-to-speech engine with Piper TTS (primary) and pyttsx3 (fallback).

    USAGE:
        tts = TextToSpeech()

        # Speak text aloud
        tts.speak("Hello, I am Jarvis.")

        # Generate audio file
        result = tts.synthesize("Hello World", output_path="output.wav")
    """

    def __init__(self):
        self._piper_available = False
        self._pyttsx3_engine = None
        self._initialized = False

    def initialize(self) -> str:
        """
        Initialize TTS. Tries Piper first, falls back to pyttsx3.
        Returns: "piper", "pyttsx3", or "none"
        """
        if self._initialized:
            return self._get_engine_name()

        # Try Piper
        if self._check_piper():
            self._piper_available = True
            console_log.info("TTS: Using Piper TTS")
            self._initialized = True
            return "piper"

        # Try pyttsx3
        if self._init_pyttsx3():
            console_log.info("TTS: Using pyttsx3 (fallback)")
            self._initialized = True
            return "pyttsx3"

        console_log.warning("TTS: No TTS engine available")
        self._initialized = True
        return "none"

    def speak(self, text: str, blocking: bool = True) -> Dict[str, Any]:
        """
        Speak text aloud through the system speakers.

        Args:
            text: Text to speak
            blocking: If True, wait for speech to finish before returning

        Returns:
            {"success": bool, "engine": str, "duration_ms": float}
        """
        if not self._initialized:
            self.initialize()

        if not text.strip():
            return {"success": False, "engine": "none", "message": "Empty text"}

        start = time.time()
        console_log.info(f"TTS speaking: '{text[:60]}...' " if len(text) > 60 else f"TTS speaking: '{text}'")

        if self._piper_available:
            result = self._speak_piper(text)
        elif self._pyttsx3_engine:
            result = self._speak_pyttsx3(text, blocking)
        else:
            return {
                "success": False,
                "engine": "none",
                "message": "No TTS engine available. Install piper-tts or pyttsx3.",
            }

        result["duration_ms"] = round((time.time() - start) * 1000, 2)
        return result

    def synthesize(self, text: str, output_path: str = None) -> Dict[str, Any]:
        """
        Generate audio from text and save to a WAV file.

        Args:
            text: Text to synthesize
            output_path: Where to save the WAV file (temp file if None)

        Returns:
            {"success": bool, "audio_path": str, "duration_ms": float}
        """
        if not self._initialized:
            self.initialize()

        if output_path is None:
            tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            output_path = tmp.name
            tmp.close()

        start = time.time()

        if self._piper_available:
            result = self._synthesize_piper(text, output_path)
        else:
            result = {"success": False, "message": "Piper not available for file synthesis"}

        result["audio_path"] = output_path
        result["duration_ms"] = round((time.time() - start) * 1000, 2)
        return result

    # ─────────────────────────────────────────────
    # Piper TTS
    # ─────────────────────────────────────────────

    def _check_piper(self) -> bool:
        """Check if Piper TTS is installed and a voice model exists."""
        try:
            import piper
            # Check if voice model exists
            voice_path = VOICES_DIR / f"{DEFAULT_VOICE}.onnx"
            if voice_path.exists():
                return True
            else:
                console_log.info(
                    f"Piper installed but no voice model found at {voice_path}. "
                    f"Download with: python -m piper --download-dir {VOICES_DIR} {DEFAULT_VOICE}"
                )
                return False
        except ImportError:
            return False

    def _speak_piper(self, text: str) -> Dict[str, Any]:
        """Synthesize and play audio using Piper."""
        try:
            # Synthesize to temp file
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp_path = tmp.name

            synth_result = self._synthesize_piper(text, tmp_path)

            if not synth_result["success"]:
                return synth_result

            # Play the audio file
            self._play_audio(tmp_path)
            os.unlink(tmp_path)

            return {"success": True, "engine": "piper"}

        except Exception as e:
            return {"success": False, "engine": "piper", "error": str(e)}

    def _synthesize_piper(self, text: str, output_path: str) -> Dict[str, Any]:
        """Use Piper to synthesize text to a WAV file."""
        try:
            from piper import PiperVoice

            voice_path = VOICES_DIR / f"{DEFAULT_VOICE}.onnx"
            config_path = VOICES_DIR / f"{DEFAULT_VOICE}.onnx.json"

            voice = PiperVoice.load(str(voice_path), config_path=str(config_path))

            with open(output_path, "wb") as wav_file:
                import wave
                with wave.open(wav_file, "w") as wav:
                    wav.setnchannels(1)
                    wav.setsampwidth(2)
                    wav.setframerate(voice.config.sample_rate)
                    voice.synthesize(text, wav)

            return {"success": True, "engine": "piper"}

        except Exception as e:
            return {"success": False, "engine": "piper", "error": str(e)}

    # ─────────────────────────────────────────────
    # pyttsx3 fallback
    # ─────────────────────────────────────────────

    def _init_pyttsx3(self) -> bool:
        """Initialize pyttsx3 engine."""
        try:
            import pyttsx3
            self._pyttsx3_engine = pyttsx3.init()
            # Set reasonable speech rate (default is often too fast)
            self._pyttsx3_engine.setProperty("rate", 175)
            return True
        except Exception:
            return False

    def _speak_pyttsx3(self, text: str, blocking: bool = True) -> Dict[str, Any]:
        """Speak using pyttsx3."""
        try:
            self._pyttsx3_engine.say(text)
            if blocking:
                self._pyttsx3_engine.runAndWait()
            return {"success": True, "engine": "pyttsx3"}
        except Exception as e:
            return {"success": False, "engine": "pyttsx3", "error": str(e)}

    # ─────────────────────────────────────────────
    # Audio playback
    # ─────────────────────────────────────────────

    def _play_audio(self, audio_path: str) -> None:
        """Play a WAV file through system speakers."""
        system = platform.system()
        try:
            if system == "Windows":
                import winsound
                winsound.PlaySound(audio_path, winsound.SND_FILENAME)
            elif system == "Darwin":
                subprocess.run(["afplay", audio_path], check=True)
            else:
                # Linux: try aplay, then paplay, then mpg123
                for player in ["aplay", "paplay", "mpg123"]:
                    try:
                        subprocess.run([player, audio_path], check=True, capture_output=True)
                        break
                    except (subprocess.CalledProcessError, FileNotFoundError):
                        continue
        except Exception as e:
            console_log.warning(f"Audio playback error: {e}")

    def _get_engine_name(self) -> str:
        if self._piper_available:
            return "piper"
        if self._pyttsx3_engine:
            return "pyttsx3"
        return "none"

    @property
    def is_available(self) -> bool:
        if not self._initialized:
            self.initialize()
        return self._piper_available or self._pyttsx3_engine is not None


# Singleton
tts = TextToSpeech()
