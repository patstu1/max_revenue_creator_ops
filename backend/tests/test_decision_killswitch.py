import pytest

from app.config import settings
from app.services.decision_service import _should_low_cvr_kill


def test_low_cvr_killswitch_trips_when_unprofitable_and_low_cvr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "REVENUE_LOOP_LOW_CVR_KILLSWITCH_ENABLED", True)
    monkeypatch.setattr(settings, "REVENUE_LOOP_LOW_CVR_MIN_CLICKS", 40)
    monkeypatch.setattr(settings, "REVENUE_LOOP_LOW_CVR_MAX_CVR", 0.003)
    assert _should_low_cvr_kill(clicks=100, conversions=0, profit_cents=-50) is True


def test_low_cvr_killswitch_does_not_trip_when_profitable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "REVENUE_LOOP_LOW_CVR_KILLSWITCH_ENABLED", True)
    monkeypatch.setattr(settings, "REVENUE_LOOP_LOW_CVR_MIN_CLICKS", 40)
    monkeypatch.setattr(settings, "REVENUE_LOOP_LOW_CVR_MAX_CVR", 0.003)
    assert _should_low_cvr_kill(clicks=100, conversions=0, profit_cents=25) is False
