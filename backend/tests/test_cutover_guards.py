import pytest

from app.config import settings
from app.routes.postback import _postback_canonical_event_type
from app.services import attribution


@pytest.mark.asyncio
async def test_legacy_conversion_write_blocked_in_cutover(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES", True)
    with pytest.raises(RuntimeError, match="Legacy attribution writes are disabled"):
        await attribution.create_conversion_event(None, {})  # type: ignore[arg-type]


def test_postback_event_type_uses_non_legacy_when_cutover_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES", True)
    assert _postback_canonical_event_type("conversion_recorded") == "conversion_recorded"
