import os
import re
import uuid
from pathlib import Path

import httpx
import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.provider_registry import get_provider_config_typed

logger = structlog.get_logger()

STORAGE_BASE = os.getenv("MEDIA_LOCAL_PATH", "/app/storage/media")


async def generate_speech(
    session: AsyncSession,
    text: str,
    voice: str = "alloy",
    model: str = "tts-1-hd",
    speed: float = 1.0,
) -> str:
    config = await get_provider_config_typed(session, "openai")
    api_key = config.get("api_key") or os.getenv("OPENAI_API_KEY", "")
    if not api_key:
        raise ValueError("OpenAI API key not configured for TTS")

    output_dir = Path(STORAGE_BASE) / "tts"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = str(output_dir / f"{uuid.uuid4()}.mp3")

    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            "https://api.openai.com/v1/audio/speech",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "input": text,
                "voice": voice,
                "speed": speed,
                "response_format": "mp3",
            },
        )
        resp.raise_for_status()

        with open(output_path, "wb") as f:
            f.write(resp.content)

    logger.info("tts_generated", path=output_path, voice=voice, chars=len(text))
    return output_path


def convert_script_to_spoken_form(script: str) -> str:
    spoken = script
    spoken = re.sub(r"\b(\d+)%\b", r"\1 percent", spoken)
    spoken = re.sub(r"\b(\d+)x\b", r"\1 times", spoken)
    spoken = spoken.replace("&", "and")
    spoken = spoken.replace("w/", "with")
    spoken = spoken.replace("b/c", "because")
    spoken = re.sub(r"\bvs\.?\b", "versus", spoken)
    spoken = re.sub(r"\betc\.?\b", "et cetera", spoken)
    spoken = re.sub(r"\be\.g\.?\b", "for example", spoken)
    spoken = re.sub(r"\bi\.e\.?\b", "that is", spoken)
    spoken = re.sub(r"\bDr\.\b", "Doctor", spoken)
    spoken = re.sub(r"[#@]", "", spoken)
    spoken = re.sub(r"\s+", " ", spoken).strip()
    return spoken


def shorten_for_avatar_delivery(script: str, max_seconds: int = 30) -> str:
    words_per_second = 2.5
    max_words = int(max_seconds * words_per_second)
    words = script.split()
    if len(words) <= max_words:
        return script

    shortened = " ".join(words[:max_words])
    last_period = shortened.rfind(".")
    last_question = shortened.rfind("?")
    last_excl = shortened.rfind("!")
    last_sentence_end = max(last_period, last_question, last_excl)

    if last_sentence_end > len(shortened) * 0.5:
        shortened = shortened[: last_sentence_end + 1]

    return shortened


def add_natural_pause_markers(script: str) -> str:
    marked = script
    marked = re.sub(r"\.(\s)", r".\1... ", marked)
    marked = re.sub(r"\?(\s)", r"?\1... ", marked)
    marked = re.sub(r"—", " ... ", marked)
    marked = re.sub(r" - ", " ... ", marked)
    marked = re.sub(r"\.{4,}", "...", marked)
    return marked


def create_platform_spoken_variants(script: str, platform: str) -> str:
    spoken = convert_script_to_spoken_form(script)

    max_seconds_map = {
        "tiktok": 30,
        "instagram_reels": 30,
        "facebook_reels": 30,
        "youtube_shorts": 55,
        "snapchat_spotlight": 25,
        "pinterest": 20,
        "x": 25,
        "threads": 25,
    }

    max_sec = max_seconds_map.get(platform.lower(), 30)
    shortened = shorten_for_avatar_delivery(spoken, max_sec)
    return add_natural_pause_markers(shortened)
