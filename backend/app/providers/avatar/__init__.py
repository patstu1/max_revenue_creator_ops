from app.providers.avatar.base import AvatarProviderBase
from app.providers.avatar.heygen_adapter import HeyGenAdapter
from app.providers.avatar.synthesia_adapter import SynthesiaAdapter

_PROVIDERS: dict[str, AvatarProviderBase] = {
    "heygen": HeyGenAdapter(),
    "synthesia": SynthesiaAdapter(),
}


def get_avatar_provider(name: str) -> AvatarProviderBase | None:
    return _PROVIDERS.get(name)


def list_avatar_providers() -> list[str]:
    return list(_PROVIDERS.keys())
