import uuid
from types import SimpleNamespace

import pytest

from app.config import settings
from app.services import posting_service, publisher_bridge_service
from app.services.publisher_bridge_service import PermanentPublishError, PublishRequest


class _DummySession:
    def add(self, _obj) -> None:
        return None

    def flush(self) -> None:
        return None


def test_simulation_blocked_in_prod(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "APP_ENV", "prod")
    monkeypatch.setattr(settings, "REVENUE_LOOP_PUBLISHER_WEBHOOK_URL", "")
    monkeypatch.setattr(settings, "ALLOW_SIMULATION_PUBLISH", True)
    monkeypatch.setattr(settings, "PUBLIC_API_BASE_URL", "http://localhost:8000")

    item = SimpleNamespace(
        id=uuid.uuid4(),
        status="draft",
        content_post_id=None,
        bitly_link=None,
        platform="instagram",
        caption="test",
        script_text="test",
        video_url=None,
        machine_meta={},
    )

    with pytest.raises(RuntimeError, match="Production publish requires"):
        posting_service.post_content(_DummySession(), item)


def test_stub_adapter_blocked_in_prod(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "APP_ENV", "prod")
    monkeypatch.setattr(settings, "REVENUE_LOOP_PUBLISHER_PROVIDER", "stub")

    req = PublishRequest(
        event="publish_short_form",
        source="test",
        content_id=str(uuid.uuid4()),
        post_id=str(uuid.uuid4()),
        platform="instagram",
        caption="cap",
        script_text="script",
        tracking_url="https://example.com",
    )

    with pytest.raises(PermanentPublishError, match="must be 'buffer'"):
        publisher_bridge_service.execute_publish_request(req)
