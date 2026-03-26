import os
from pathlib import Path

import httpx
import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.providers.avatar.base import AvatarProviderBase
from app.services.provider_registry import get_provider_config

logger = structlog.get_logger()

HEYGEN_BASE = "https://api.heygen.com"


class HeyGenAdapter(AvatarProviderBase):
    provider_name = "heygen"

    async def _get_api_key(self, session: AsyncSession) -> str:
        config = await get_provider_config(session, "avatar")
        key = config.get("api_key") or os.getenv("HEYGEN_API_KEY", "")
        if not key:
            raise ValueError("HeyGen API key not configured")
        return key

    async def _headers(self, session: AsyncSession) -> dict:
        key = await self._get_api_key(session)
        return {
            "X-Api-Key": key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def list_avatars(self, session: AsyncSession) -> list[dict]:
        headers = await self._headers(session)
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(f"{HEYGEN_BASE}/v2/avatars", headers=headers)
            resp.raise_for_status()
            data = resp.json()

        avatars = []
        for avatar in data.get("data", {}).get("avatars", []):
            avatars.append({
                "provider_avatar_id": avatar.get("avatar_id"),
                "name": avatar.get("avatar_name"),
                "gender": avatar.get("gender"),
                "preview_url": avatar.get("preview_image_url"),
            })
        return avatars

    async def list_voices(self, session: AsyncSession) -> list[dict]:
        headers = await self._headers(session)
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(f"{HEYGEN_BASE}/v2/voices", headers=headers)
            resp.raise_for_status()
            data = resp.json()

        voices = []
        for voice in data.get("data", {}).get("voices", []):
            voices.append({
                "provider_voice_id": voice.get("voice_id"),
                "name": voice.get("display_name") or voice.get("name"),
                "language": voice.get("language"),
                "gender": voice.get("gender"),
                "preview_url": voice.get("preview_audio"),
            })
        return voices

    async def list_templates(self, session: AsyncSession) -> list[dict]:
        headers = await self._headers(session)
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(f"{HEYGEN_BASE}/v2/templates", headers=headers)
            resp.raise_for_status()
            data = resp.json()

        templates = []
        for tmpl in data.get("data", {}).get("templates", []):
            templates.append({
                "provider_template_id": tmpl.get("template_id"),
                "name": tmpl.get("name"),
                "thumbnail": tmpl.get("thumbnail_image_url"),
            })
        return templates

    async def create_video_from_script(
        self,
        session: AsyncSession,
        *,
        script: str,
        avatar_id: str | None = None,
        voice_id: str | None = None,
        template_id: str | None = None,
    ) -> dict:
        headers = await self._headers(session)

        if template_id:
            payload = {
                "template_id": template_id,
                "title": "CreatorOps Render",
                "variables": {
                    "script": {"value": script},
                },
            }
            endpoint = f"{HEYGEN_BASE}/v2/template"
        else:
            talk_config = {"type": "text", "input": script}
            if voice_id:
                talk_config["voice_id"] = voice_id

            clip = {"avatar_id": avatar_id or "default", "input": talk_config}

            payload = {
                "video_inputs": [
                    {
                        "character": {"type": "avatar", "avatar_id": avatar_id or "default", "avatar_style": "normal"},
                        "voice": {"type": "text", "input_text": script, "voice_id": voice_id or "default"},
                    }
                ],
                "dimension": {"width": 1080, "height": 1920},
                "aspect_ratio": "9:16",
                "title": "CreatorOps Render",
            }
            endpoint = f"{HEYGEN_BASE}/v2/video/generate"

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(endpoint, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        video_id = data.get("data", {}).get("video_id")
        logger.info("heygen_video_created", video_id=video_id)

        return {"job_id": video_id, "video_id": video_id, "provider": "heygen"}

    async def create_video_from_audio(
        self,
        session: AsyncSession,
        *,
        audio_path: str,
        avatar_id: str | None = None,
        template_id: str | None = None,
    ) -> dict:
        headers = await self._headers(session)
        del headers["Content-Type"]

        async with httpx.AsyncClient(timeout=120.0) as client:
            with open(audio_path, "rb") as f:
                resp = await client.post(
                    f"{HEYGEN_BASE}/v1/video.generate",
                    headers=headers,
                    files={"audio": f},
                    data={
                        "avatar_id": avatar_id or "default",
                        "dimension": "1080x1920",
                    },
                )
            resp.raise_for_status()
            data = resp.json()

        video_id = data.get("data", {}).get("video_id")
        return {"job_id": video_id, "video_id": video_id, "provider": "heygen"}

    async def get_render_status(self, session: AsyncSession, job_id: str) -> dict:
        headers = await self._headers(session)
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(
                f"{HEYGEN_BASE}/v1/video_status.get",
                headers=headers,
                params={"video_id": job_id},
            )
            resp.raise_for_status()
            data = resp.json()

        status_map = {
            "completed": "completed",
            "processing": "rendering",
            "pending": "pending",
            "failed": "failed",
        }
        raw_status = data.get("data", {}).get("status", "unknown")
        video_url = data.get("data", {}).get("video_url")

        return {
            "status": status_map.get(raw_status, raw_status),
            "video_id": job_id,
            "video_url": video_url,
            "duration": data.get("data", {}).get("duration"),
            "raw": data,
        }

    async def download_rendered_video(
        self, session: AsyncSession, video_url: str, local_path: str
    ) -> str:
        Path(local_path).parent.mkdir(parents=True, exist_ok=True)
        async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
            resp = await client.get(video_url)
            resp.raise_for_status()
            with open(local_path, "wb") as f:
                f.write(resp.content)
        logger.info("heygen_video_downloaded", path=local_path)
        return local_path

    async def validate_credentials(self, session: AsyncSession) -> dict:
        try:
            headers = await self._headers(session)
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(f"{HEYGEN_BASE}/v2/avatars", headers=headers)
                resp.raise_for_status()
            return {"valid": True, "provider": "heygen"}
        except Exception as e:
            return {"valid": False, "provider": "heygen", "error": str(e)}

    async def get_provider_limits(self, session: AsyncSession) -> dict:
        headers = await self._headers(session)
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(f"{HEYGEN_BASE}/v1/user/remaining_quota", headers=headers)
            resp.raise_for_status()
            data = resp.json()

        return {
            "provider": "heygen",
            "remaining_quota": data.get("data", {}).get("remaining_quota"),
            "raw": data,
        }
