"""Tests for PagerDuty/Opsgenie/generic incident alerting."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services import alerting_service


@pytest.mark.asyncio
async def test_notify_skipped_when_no_channels_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(alerting_service.settings, "ALERTING_ENABLED", True)
    monkeypatch.setattr(alerting_service.settings, "PAGERDUTY_ROUTING_KEY", "")
    monkeypatch.setattr(alerting_service.settings, "OPSGENIE_API_KEY", "")
    monkeypatch.setattr(alerting_service.settings, "INCIDENT_WEBHOOK_URL", "")

    out = await alerting_service.notify_incident(title="t", detail="d")
    assert out == {"pagerduty": "skipped", "opsgenie": "skipped", "webhook": "skipped"}


@pytest.mark.asyncio
async def test_notify_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(alerting_service.settings, "ALERTING_ENABLED", False)
    monkeypatch.setattr(alerting_service.settings, "PAGERDUTY_ROUTING_KEY", "rk")

    out = await alerting_service.notify_incident(title="t", detail="d")
    assert out["pagerduty"] == "disabled"


@pytest.mark.asyncio
async def test_pagerduty_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(alerting_service.settings, "ALERTING_ENABLED", True)
    monkeypatch.setattr(alerting_service.settings, "PAGERDUTY_ROUTING_KEY", "test-routing-key")
    monkeypatch.setattr(alerting_service.settings, "OPSGENIE_API_KEY", "")
    monkeypatch.setattr(alerting_service.settings, "INCIDENT_WEBHOOK_URL", "")

    mock_post = AsyncMock()
    mock_post.return_value.raise_for_status = MagicMock()
    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=MagicMock(post=mock_post))
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("app.services.alerting_service.httpx.AsyncClient", return_value=mock_client):
        out = await alerting_service.notify_incident(title="Hello", detail="Body", severity="critical")

    assert out["pagerduty"] == "ok"
    assert out["opsgenie"] == "skipped"
    assert mock_post.called
    call_kw = mock_post.call_args
    assert alerting_service.PAGERDUTY_EVENTS_URL in str(call_kw)


@pytest.mark.asyncio
async def test_opsgenie_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(alerting_service.settings, "ALERTING_ENABLED", True)
    monkeypatch.setattr(alerting_service.settings, "PAGERDUTY_ROUTING_KEY", "")
    monkeypatch.setattr(alerting_service.settings, "OPSGENIE_API_KEY", "genie-key")
    monkeypatch.setattr(alerting_service.settings, "OPSGENIE_API_URL", "https://api.opsgenie.com/v2/alerts")
    monkeypatch.setattr(alerting_service.settings, "INCIDENT_WEBHOOK_URL", "")

    mock_post = AsyncMock()
    mock_post.return_value.raise_for_status = MagicMock()
    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=MagicMock(post=mock_post))
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("app.services.alerting_service.httpx.AsyncClient", return_value=mock_client):
        out = await alerting_service.notify_incident(title="Alert", detail="Desc")

    assert out["opsgenie"] == "ok"
    assert mock_post.called
    url = mock_post.call_args[0][0]
    assert "opsgenie.com" in url
