"""
api/voice.py
=============
Voice endpoints: speech-to-text and text-to-speech.

ENDPOINTS:
  POST /voice/transcribe   ← Upload audio file, get text back
  POST /voice/speak        ← Send text, get audio back (or play on server)
  POST /voice/chat         ← Full voice round-trip: audio in → LLM → audio out
  GET  /voice/status       ← Check voice system availability
  POST /voice/record       ← Record from server microphone (if available)
"""

import os
import tempfile
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from debug.logger import console_log
from voice.transcriber import transcriber
from voice.tts import tts


router = APIRouter(prefix="/voice", tags=["Voice"])


# ─────────────────────────────────────────────
# Response models
# ─────────────────────────────────────────────

class TranscribeResponse(BaseModel):
    text: str
    language: str = ""
    language_prob: float = 0.0
    duration_ms: float = 0.0
    segments: list = []


class SpeakRequest(BaseModel):
    text: str
    return_audio: bool = False  # If True, return WAV file; if False, play on server


class VoiceChatRequest(BaseModel):
    session_id: Optional[str] = None


# ─────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────

@router.post(
    "/transcribe",
    response_model=TranscribeResponse,
    summary="Transcribe audio to text",
    description=(
        "Upload an audio file (WAV, MP3, M4A, etc.) and receive the transcribed text. "
        "Uses faster-whisper for local, offline transcription."
    ),
)
async def transcribe_audio(
    file: UploadFile = File(..., description="Audio file to transcribe"),
) -> TranscribeResponse:
    """
    Transcribe an uploaded audio file.

    SUPPORTED FORMATS: WAV, MP3, M4A, OGG, FLAC, WebM
    LANGUAGES: Auto-detected (supports 99 languages)

    HOW TO TEST:
      Record a voice message and upload it here.
      The response includes the text, detected language, and word-level timestamps.
    """
    if not transcriber.is_loaded:
        try:
            transcriber.load()
        except ImportError as e:
            raise HTTPException(
                status_code=503,
                detail=f"Whisper not available: {str(e)}. Install: pip install faster-whisper"
            )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty audio file")

    filename = file.filename or "audio.wav"
    console_log.info(f"Transcribing upload: {filename} ({len(content)} bytes)")

    result = transcriber.transcribe_bytes(content, filename)

    if "error" in result:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {result['error']}")

    return TranscribeResponse(**result)


@router.post(
    "/speak",
    summary="Convert text to speech",
    description=(
        "Send text and receive synthesized audio (WAV file) or play it on the server. "
        "Uses Piper TTS (if installed) or pyttsx3 as fallback."
    ),
)
async def speak_text(request: SpeakRequest):
    """
    Convert text to speech.

    If return_audio=True: returns a WAV file download.
    If return_audio=False: plays audio on the server machine and returns status.
    """
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    if request.return_audio:
        # Synthesize to file and return it
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name

        result = tts.synthesize(request.text, output_path=tmp_path)

        if not result["success"]:
            raise HTTPException(
                status_code=503,
                detail=f"TTS synthesis failed: {result.get('message', result.get('error', 'unknown'))}"
            )

        return FileResponse(
            tmp_path,
            media_type="audio/wav",
            filename="response.wav",
            background=None,
        )
    else:
        # Play on server
        result = tts.speak(request.text)
        if not result["success"]:
            raise HTTPException(
                status_code=503,
                detail=f"TTS failed: {result.get('message', result.get('error', 'unknown'))}"
            )
        return {"success": True, "engine": result.get("engine"), "duration_ms": result.get("duration_ms")}


@router.post(
    "/chat",
    summary="Full voice round-trip: audio → LLM → audio",
    description=(
        "Upload audio, transcribe it, send to LLM, and get audio response back. "
        "This is the complete voice assistant pipeline in one endpoint."
    ),
)
async def voice_chat(
    file: UploadFile = File(..., description="Audio file with user's voice message"),
    session_id: Optional[str] = Form(default=None),
    return_audio: bool = Form(default=False),
):
    """
    Complete voice pipeline:
      1. Transcribe uploaded audio → text
      2. Send text to LLM (with session context)
      3. Return LLM response as text + optional audio

    This endpoint chains /voice/transcribe → /chat → /voice/speak.
    """
    # Step 1: Transcribe
    if not transcriber.is_loaded:
        try:
            transcriber.load()
        except ImportError as e:
            raise HTTPException(status_code=503, detail=str(e))

    content = await file.read()
    filename = file.filename or "audio.wav"
    transcription = transcriber.transcribe_bytes(content, filename)

    if not transcription.get("text"):
        raise HTTPException(status_code=400, detail="Could not transcribe audio — no speech detected")

    user_text = transcription["text"]
    console_log.info(f"Voice chat transcribed: '{user_text}'")

    # Step 2: Send to LLM (uses the same provider as /chat endpoint)
    from api.chat import _get_or_create_session
    from config.settings import settings

    # Use the same provider-aware engine as the /chat endpoint
    if settings.llm.provider == "ollama":
        from models.ollama_inference import ollama_inference as _llm
    else:
        from models.inference import llm_inference as _llm

    session_id, history = _get_or_create_session(session_id)

    # Build messages list (system prompt + history + current user message)
    from config.settings import settings as _s
    messages = [{"role": "system", "content": _s.assistant.system_prompt}]
    messages.extend(history[-((_s.assistant.max_context_turns) * 2):])
    messages.append({"role": "user", "content": user_text})

    response_text = _llm.generate(messages=messages)

    # Update history
    history.append({"role": "user", "content": user_text})
    history.append({"role": "assistant", "content": response_text})

    result = {
        "transcription": user_text,
        "response": response_text,
        "session_id": session_id,
        "language": transcription.get("language", ""),
    }

    # Step 3: Optionally synthesize response
    if return_audio:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name
        synth = tts.synthesize(response_text, output_path=tmp_path)
        if synth["success"]:
            result["audio_path"] = tmp_path
            # Return audio file
            return FileResponse(tmp_path, media_type="audio/wav", filename="response.wav")

    return result


@router.get(
    "/status",
    summary="Check voice system status",
)
async def voice_status():
    """Returns availability of STT and TTS components."""
    tts_engine = tts.initialize()

    return {
        "stt": {
            "available": transcriber.is_loaded,
            "engine": "faster-whisper",
            "model": transcriber._model_size,
            "note": "Load on first use or call POST /voice/transcribe",
        },
        "tts": {
            "available": tts.is_available,
            "engine": tts_engine,
            "note": "Install piper-tts for best quality, pyttsx3 for fallback",
        },
    }


@router.post(
    "/record",
    summary="Record from server microphone and transcribe",
    description="Records audio from the server's microphone for the specified duration.",
)
async def record_and_transcribe(duration: float = 5.0):
    """
    Record from the server's microphone and transcribe.

    NOTE: This only works if the server has a microphone attached.
    For browser-based recording, use POST /voice/transcribe instead.

    REQUIRES: pip install sounddevice soundfile
    """
    if not transcriber.is_loaded:
        transcriber.load()

    result = transcriber.record_and_transcribe(duration_seconds=duration)

    if "error" in result:
        raise HTTPException(status_code=500, detail=result["error"])

    return TranscribeResponse(**result)
