"""Smoke tests for observability (metrics, correlation IDs, health)."""


def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json().get("status") == "ok"


def test_metrics_exposed(client):
    r = client.get("/metrics")
    assert r.status_code == 200
    body = r.text
    assert "http_requests_total" in body or "process_cpu_seconds" in body
    assert "creator_ops_publish_lifecycle_events_total" in body
    assert "creator_ops_webhook_security_events_total" in body


def test_correlation_id_header_echo(client):
    cid = "00000000-0000-0000-0000-00000000a1b2"
    r = client.get("/health", headers={"X-Request-ID": cid})
    assert r.headers.get("X-Request-ID") == cid
    assert r.headers.get("X-Correlation-ID") == cid


def test_unknown_route_is_404_not_global_500(client):
    r = client.get("/api/route-that-does-not-exist-xyz")
    assert r.status_code == 404
