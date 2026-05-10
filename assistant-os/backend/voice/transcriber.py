"""
voice/transcriber.py
=====================
Speech-to-text using faster-whisper.

WHAT IS FASTER-WHISPER:
  A reimplementation of OpenAI's Whisper model using CTranslate2.
  CTranslate2 is an optimized inference engine — 4x faster than original Whisper
  with the same accuracy, using less memory.

  Whisper is a transformer model trained on 680,000 hours of multilingual audio.
  It's extremely accurate, handles accents, background noise, and multiple languages.

MODEL SIZES:
  tiny    → fastest, least accurate, ~39MB
  base    → good balance for simple commands, ~74MB
  small   → better accuracy, ~244MB  ← recommended default
  medium  → high accuracy, ~769MB
  large-v3 → best accuracy, ~1.5GB

HOW IT WORKS:
  1. Record audio from microphone (sounddevice)
  2. Save as WAV file (or pass as numpy array)
  3. faster-whisper processes the audio
  4. Returns transcribed text + language + confidence

AUDIO PIPELINE:
  Microphone → numpy array (float32, 16kHz mono) → Whisper → text

WHY 16kHz:
  Whisper was trained on 16kHz audio.
  Higher sample rates are downsampled automatically.
  Lower sample rates lose quality.
"""

import io
import os
import tempfile
import time
from pathlib import Path
from typing import Dict, Any, Optional, Tuple

import numpy as np

from config.settings import settings
from debug.logger import console_log


class Transcriber:
    """
    Speech-to-text using faster-whisper.

    USAGE:
        transcriber = Transcriber()
        transcriber.load()

        # Transcribe from audio file
        result = transcriber.transcribe_file("audio.wav")
        print(result["text"])

        # Transcribe from numpy array (from microphone)
        result = transcriber.transcribe_array(audio_array, sample_rate=16000)
        print(result["text"])
    """

    def __init__(self, model_size: str = "base"):
        self._model = None
        self._model_size = model_size
        self._is_loaded = False

    def load(self) -> None:
        """Load the Whisper model."""
        if self._is_loaded:
            return

        console_log.info(f"Loading Whisper model: {self._model_size}")
        start = time.time()

        try:
            from faster_whisper import WhisperModel

            # device="cpu" works everywhere
            # compute_type="int8" is fastest on CPU (quantized)
            # compute_type="float16" is faster on GPU
            self._model = WhisperModel(
                self._model_size,
                device="cpu",
                compute_type="int8",
            )
            self._is_loaded = True
            elapsed = time.time() - start
            console_log.info(f"Whisper model loaded in {elapsed:.1f}s")

        except ImportError:
            raise ImportError(
                "faster-whisper not installed. "
                "Run: pip install faster-whisper"
            )

    def transcribe_file(self, audio_path: str | Path) -> Dict[str, Any]:
        """
        Transcribe an audio file.

        Args:
            audio_path: Path to WAV, MP3, or other audio file

        Returns:
            {
              "text": str,           # Transcribed text
              "language": str,       # Detected language code (e.g., "en")
              "language_prob": float, # Language detection confidence
              "duration_ms": float,  # Processing time
              "segments": list,      # Word-level segments with timestamps
            }
        """
        if not self._is_loaded:
            self.load()

        start = time.time()
        console_log.info(f"Transcribing: {audio_path}")

        try:
            # transcribe() returns (segments_generator, info)
            segments, info = self._model.transcribe(
                str(audio_path),
                beam_size=5,           # Higher = more accurate but slower
                language=None,         # Auto-detect language
                vad_filter=True,       # Voice Activity Detection: skip silence
                vad_parameters={
                    "min_silence_duration_ms": 500,  # Ignore silences < 500ms
                },
            )

            # Collect all segments (generator → list)
            segment_list = []
            full_text_parts = []

            for segment in segments:
                segment_list.append({
                    "start": segment.start,
                    "end": segment.end,
                    "text": segment.text.strip(),
                })
                full_text_parts.append(segment.text.strip())

            full_text = " ".join(full_text_parts).strip()
            duration_ms = (time.time() - start) * 1000

            console_log.info(
                f"Transcribed in {duration_ms:.0f}ms: '{full_text[:80]}...'"
                if len(full_text) > 80 else
                f"Transcribed in {duration_ms:.0f}ms: '{full_text}'"
            )

            return {
                "text": full_text,
                "language": info.language,
                "language_prob": round(info.language_probability, 3),
                "duration_ms": round(duration_ms, 2),
                "segments": segment_list,
            }

        except Exception as e:
            console_log.error(f"Transcription error: {e}")
            return {
                "text": "",
                "language": "unknown",
                "language_prob": 0.0,
                "duration_ms": 0,
                "segments": [],
                "error": str(e),
            }

    def transcribe_bytes(self, audio_bytes: bytes, filename: str = "audio.wav") -> Dict[str, Any]:
        """
        Transcribe audio from raw bytes (used by the API endpoint).
        Saves to a temp file, transcribes, then cleans up.
        """
        with tempfile.NamedTemporaryFile(
            suffix=Path(filename).suffix or ".wav",
            delete=False
        ) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        try:
            return self.transcribe_file(tmp_path)
        finally:
            os.unlink(tmp_path)  # Always clean up temp file

    def record_and_transcribe(
        self,
        duration_seconds: float = 5.0,
        sample_rate: int = 16000,
    ) -> Dict[str, Any]:
        """
        Record from microphone and transcribe.

        Args:
            duration_seconds: How long to record
            sample_rate: Audio sample rate (16000 recommended for Whisper)

        Returns:
            Same as transcribe_file()

        REQUIRES: pip install sounddevice soundfile
        """
        try:
            import sounddevice as sd
            import soundfile as sf
        except ImportError:
            return {
                "text": "",
                "error": "sounddevice/soundfile not installed. Run: pip install sounddevice soundfile",
            }

        console_log.info(f"Recording for {duration_seconds}s...")

        # Record audio as numpy array
        audio_array = sd.rec(
            int(duration_seconds * sample_rate),
            samplerate=sample_rate,
            channels=1,
            dtype=np.float32,
        )
        sd.wait()  # Wait for recording to finish

        console_log.info("Recording complete, transcribing...")

        # Save to temp WAV file
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            sf.write(tmp.name, audio_array, sample_rate)
            tmp_path = tmp.name

        try:
            return self.transcribe_file(tmp_path)
        finally:
            os.unlink(tmp_path)

    @property
    def is_loaded(self) -> bool:
        return self._is_loaded


# Singleton
transcriber = Transcriber(model_size="base")
