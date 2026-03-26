import os
from pathlib import Path

import httpx
import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.providers.avatar.base import AvatarProviderBase
from app.services.provider_registry import get_provider_config

logger = structlog.get_logger()

SYNTHESIA_BASE = "https://api.synthesia.io"


class SynthesiaAdapter(AvatarProviderBase):
    provider_name = "synthesia"

    async def _get_api_key(self, session: AsyncSession) -> str:
        config = await get_provider_config(session, "synthesia")
        key = config.get("api_key") or os.getenv("SYNTHESIA_API_KEY", "")
        if not key:
            raise ValueError("Synthesia API key not configured")
        return key

    async def _headers(self, session: AsyncSession) -> dict:
        key = await self._get_api_key(session)
        return {
            "Authorization": key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def list_avatars(self, session: AsyncSession) -> list[dict]:
        headers = await self._headers(session)
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(f"{SYNTHESIA_BASE}/v2/avatars", headers=headers)
            resp.raise_for_status()
            data = resp.json()

        avatars = []
        for avatar in data.get("avatars", []):
            avatars.append({
                "provider_avatar_id": avatar.get("id"),
                "name": avatar.get("name"),
                "gender": avatar.get("gender"),
                "style": avatar.get("style"),
                "preview_url": avatar.get("thumbnail_url"),
            })
        return avatars

    async def list_voices(self, session: AsyncSession) -> list[dict]:
        headers = await self._headers(session)
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(f"{SYNTHESIA_BASE}/v2/voices", headers=headers)
            resp.raise_for_status()
            data = resp.json()

        voices = []
        for voice in data.get("voices", []):
            voices.append({
                "provider_voice_id": voice.get("id"),
                "name": voice.get("name"),
                "language": voice.get("language", {}).get("id"),
                "gender": voice.get("gender"),
                "sample_url": voice.get("sample_url"),
            })
        return voices

    async def list_templates(self, session: AsyncSession) -> list[dict]:
        headers = await self._headers(session)
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(f"{SYNTHESIA_BASE}/v2/templates", headers=headers)
            resp.raise_for_status()
            data = resp.json()

        templates = []
        for tmpl in data.get("templates", []):
            templates.append({
                "provider_template_id": tmpl.get("id"),
                "name": tmpl.get("title"),
                "thumbnail": tmpl.get("thumbnail_url"),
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
                "templateId": template_id,
                "templateData": {"script": script},
                "title": "CreatorOps Render",
                "test": False,
            }
        else:
            input_item = {
                "scriptText": script,
                "avatar": avatar_id or "anna_costume1_cameraA",
            }
            if voice_id:
                input_item["voiceId"] = voice_id

            payload = {
                "title": "CreatorOps Render",
                "input": [{"avatarSettings": input_item}],
                "aspectRatio": "9:16",
                "test": False,
            }

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{SYNTHESIA_BASE}/v2/videos", headers=headers, json=payload
            )
            resp.raise_for_status()
            data = resp.json()

        video_id = data.get("id")
        logger.info("synthesia_video_created", video_id=video_id)

        return {"job_id": video_id, "video_id": video_id, "provider": "synthesia"}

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
                    f"{SYNTHESIA_BASE}/v2/videos/fromAudio",
                    headers=headers,
                    files={"audio": f},
                    data={
                        "avatarId": avatar_id or "anna_costume1_cameraA",
                        "aspectRatio": "9:16",
                        "title": "CreatorOps Render",
                    },
                )
            resp.raise_for_status()
            data = resp.json()

        video_id = data.get("id")
        return {"job_id": video_id, "video_id": video_id, "provider": "synthesia"}

    async def get_render_status(self, session: AsyncSession, job_id: str) -> dict:
        headers = await self._headers(session)
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(
                f"{SYNTHESIA_BASE}/v2/videos/{job_id}", headers=headers
            )
            resp.raise_for_status()
            data = resp.json()

        status_map = {
            "complete": "completed",
            "in_progress": "rendering",
            "pending": "pending",
            "failed": "failed",
        }
        raw_status = data.get("status", "unknown")
        download_url = data.get("download")

        return {
            "status": status_map.get(raw_status, raw_status),
            "video_id": job_id,
            "video_url": download_url,
            "duration": data.get("duration"),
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
        logger.info("synthesia_video_downloaded", path=local_path)
        return local_path

    async def validate_credentials(self, session: AsyncSession) -> dict:
        try:
            headers = await self._headers(session)
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(f"{SYNTHESIA_BASE}/v2/avatars", headers=headers)
                resp.raise_for_status()
            return {"valid": True, "provider": "synthesia"}
        except Exception as e:
            return {"valid": False, "provider": "synthesia", "error": str(e)}

    async def get_provider_limits(self, session: AsyncSession) -> dict:
        return {
            "provider": "synthesia",
            "note": "Synthesia limits are managed via dashboard, no direct API for quota",
        }
