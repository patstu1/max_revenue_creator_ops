from app.services.attribution import _canonical_revenue_usd


def test_canonical_revenue_from_amount_cents() -> None:
    assert _canonical_revenue_usd({"amount_cents": 1234}) == 12.34


def test_canonical_revenue_from_amount_string() -> None:
    assert _canonical_revenue_usd({"amount": "19.99"}) == 19.99
