from abc import ABC, abstractmethod

from sqlalchemy.ext.asyncio import AsyncSession


class AvatarProviderBase(ABC):
    provider_name: str = ""

    @abstractmethod
    async def list_avatars(self, session: AsyncSession) -> list[dict]:
        ...

    @abstractmethod
    async def list_voices(self, session: AsyncSession) -> list[dict]:
        ...

    @abstractmethod
    async def list_templates(self, session: AsyncSession) -> list[dict]:
        ...

    @abstractmethod
    async def create_video_from_script(
        self,
        session: AsyncSession,
        *,
        script: str,
        avatar_id: str | None = None,
        voice_id: str | None = None,
        template_id: str | None = None,
    ) -> dict:
        ...

    @abstractmethod
    async def create_video_from_audio(
        self,
        session: AsyncSession,
        *,
        audio_path: str,
        avatar_id: str | None = None,
        template_id: str | None = None,
    ) -> dict:
        ...

    @abstractmethod
    async def get_render_status(self, session: AsyncSession, job_id: str) -> dict:
        ...

    @abstractmethod
    async def download_rendered_video(self, session: AsyncSession, video_url: str, local_path: str) -> str:
        ...

    @abstractmethod
    async def validate_credentials(self, session: AsyncSession) -> dict:
        ...

    @abstractmethod
    async def get_provider_limits(self, session: AsyncSession) -> dict:
        ...
