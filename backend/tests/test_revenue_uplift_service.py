from app.services.revenue_uplift_service import _compute_trend_score, _extract_offer_angle_key


def test_extract_offer_angle_key_from_meta() -> None:
    key = _extract_offer_angle_key({"offer_id": "o1", "angle": "fear"})
    assert key == ("o1", "fear")


def test_compute_trend_score_positive_when_recent_metrics_improve() -> None:
    score = _compute_trend_score(recent_epc=0.3, prior_epc=0.1, recent_cvr=0.02, prior_cvr=0.005)
    assert score > 0


def test_compute_trend_score_negative_when_recent_metrics_decline() -> None:
    score = _compute_trend_score(recent_epc=0.05, prior_epc=0.2, recent_cvr=0.002, prior_cvr=0.01)
    assert score < 0
