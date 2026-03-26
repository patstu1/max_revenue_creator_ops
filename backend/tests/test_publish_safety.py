import uuid
from types import SimpleNamespace

import pytest

from app.config import settings
from app.services import posting_service, publisher_bridge_service
from app.services.publisher_bridge_service import PermanentPublishError, PublishRequest


class _DummySession:
    def __init__(self) -> None:
        self._by_key: dict[tuple[type, object], object] = {}

    def add(self, _obj) -> None:
        obj_id = getattr(_obj, "id", None)
        if obj_id is not None:
            self._by_key[(type(_obj), obj_id)] = _obj
        return None

    def flush(self) -> None:
        return None

    def get(self, model, obj_id):
        obj = self._by_key.get((model, obj_id))
        if obj is not None:
            return obj
        for (_cls, _id), candidate in self._by_key.items():
            if _id == obj_id:
                return candidate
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


def test_real_publish_sets_publish_pending(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "APP_ENV", "dev")
    monkeypatch.setattr(settings, "REVENUE_LOOP_PUBLISHER_WEBHOOK_URL", "https://publisher.example/hook")
    monkeypatch.setattr(settings, "REVENUE_LOOP_PUBLISHING_REQUIRE_REAL", True)
    monkeypatch.setattr(settings, "PUBLIC_API_BASE_URL", "http://localhost:8000")
    monkeypatch.setattr(posting_service, "_tracked_link", lambda _url: "https://bit.ly/x")
    monkeypatch.setattr(
        posting_service.revenue_loop_attribution_service,
        "record_posting_cost_if_absent",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        posting_service,
        "_publish_via_webhook",
        lambda *_args, **_kwargs: {
            "published": True,
            "external_post_id": "ext-1",
            "post_url": "https://social.example/post/1",
        },
    )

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
    session = _DummySession()
    session.add(item)
    out = posting_service.post_content(session, item)
    assert out.status == "publish_pending"
    assert out.machine_meta.get("publish_state") == "publish_pending"
    assert out.content_post_id is not None


def test_publish_callback_transitions_to_posted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "APP_ENV", "dev")
    monkeypatch.setattr(settings, "REVENUE_LOOP_PUBLISHER_WEBHOOK_URL", "https://publisher.example/hook")
    monkeypatch.setattr(settings, "PUBLIC_API_BASE_URL", "http://localhost:8000")
    monkeypatch.setattr(posting_service, "_tracked_link", lambda _url: "https://bit.ly/x")
    monkeypatch.setattr(
        posting_service.revenue_loop_attribution_service,
        "record_posting_cost_if_absent",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        posting_service,
        "_publish_via_webhook",
        lambda *_args, **_kwargs: {"published": True},
    )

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
    session = _DummySession()
    session.add(item)
    posting_service.post_content(session, item)
    out = posting_service.apply_publish_callback(
        session,
        post_id=item.content_post_id,
        state="confirmed",
        external_post_id="ext-ok",
        video_url="https://cdn.example/video.mp4",
    )
    assert out.status == "posted"
    assert out.machine_meta.get("publish_state") == "confirmed"
    assert out.machine_meta.get("external_post_id") == "ext-ok"
