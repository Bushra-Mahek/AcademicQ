"""Audio (TTS) service with free local Windows narration fallback."""

import asyncio
import logging
import os
import subprocess
import sys
import uuid
from pathlib import Path

import httpx
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

_openai_client: AsyncOpenAI | None = None


def _get_openai_client() -> AsyncOpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
    return _openai_client


def _format_bullets_for_tts(b1: str, b2: str, b3: str) -> str:
    return f"Here is a summary. First: {b1}. Second: {b2}. Third: {b3}."


async def _openai_tts(text: str, output_dir: str) -> str:
    client = _get_openai_client()
    filename = f"{uuid.uuid4().hex}.mp3"
    filepath = os.path.join(output_dir, filename)

    logger.info("Requesting OpenAI TTS...")
    response = await client.audio.speech.create(
        model="tts-1",
        voice="nova",
        input=text,
        response_format="mp3",
    )

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    with open(filepath, "wb") as f:
        f.write(response.content)

    logger.info("Audio saved to %s", filepath)
    return filepath


async def _elevenlabs_tts(text: str, output_dir: str) -> str:
    api_key = os.environ["ELEVENLABS_API_KEY"]
    voice_id = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"

    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": text,
        "model_id": "eleven_monolingual_v1",
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
    }

    logger.info("Requesting ElevenLabs TTS...")
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()

    filename = f"{uuid.uuid4().hex}.mp3"
    filepath = os.path.join(output_dir, filename)
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    with open(filepath, "wb") as f:
        f.write(resp.content)

    logger.info("ElevenLabs audio saved to %s", filepath)
    return filepath


def _windows_tts(text: str, output_dir: str) -> str:
    filename = f"{uuid.uuid4().hex}.wav"
    filepath = os.path.abspath(os.path.join(output_dir, filename))
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    try:
        import pyttsx3

        logger.info("Generating local pyttsx3 narration...")
        engine = pyttsx3.init()
        engine.setProperty("rate", 165)
        engine.setProperty("volume", 1.0)
        engine.save_to_file(text, filepath)
        engine.runAndWait()
        engine.stop()
        if Path(filepath).exists() and Path(filepath).stat().st_size > 0:
            logger.info("Local narration saved to %s", filepath)
            return filepath
        logger.warning("pyttsx3 did not create an audio file; trying PowerShell TTS")
    except Exception:
        logger.exception("pyttsx3 TTS failed; trying PowerShell TTS")

    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$synth.Rate = 0; "
        "$synth.Volume = 100; "
        "$synth.SetOutputToWaveFile($env:TTS_OUTPUT); "
        "$synth.Speak($env:TTS_TEXT); "
        "$synth.Dispose();"
    )
    env = os.environ.copy()
    env["TTS_TEXT"] = text
    env["TTS_OUTPUT"] = filepath

    logger.info("Generating local Windows TTS narration...")
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    if not Path(filepath).exists() or Path(filepath).stat().st_size == 0:
        raise RuntimeError("Local Windows TTS did not create an audio file")
    logger.info("Local narration saved to %s", filepath)
    return filepath


async def generate_audio(
    bullet_1: str, bullet_2: str, bullet_3: str, output_dir: str
) -> str:
    """Convert 3 summary bullets to speech. Returns path to an audio file."""
    text = _format_bullets_for_tts(bullet_1, bullet_2, bullet_3)

    if os.getenv("ELEVENLABS_API_KEY"):
        return await _elevenlabs_tts(text, output_dir)
    if os.getenv("OPENAI_API_KEY") and os.getenv("USE_OPENAI_TTS") == "1":
        return await _openai_tts(text, output_dir)
    if sys.platform == "win32":
        return await asyncio.to_thread(_windows_tts, text, output_dir)
    raise RuntimeError("No free local TTS backend is configured for this OS")
