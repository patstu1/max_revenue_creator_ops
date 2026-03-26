from app.services import webhook_security_service


def test_verify_hmac_signature_ok() -> None:
    secret = "test-secret"
    timestamp = "1710000000"
    payload = '{"a":1}'
    sig = webhook_security_service.build_expected_signature(secret, timestamp, payload)
    ok, reason = webhook_security_service.verify_hmac_signature(
        secret=secret,
        timestamp=timestamp,
        signature=sig,
        payload=payload,
        tolerance_seconds=600,
        now_epoch_seconds=1710000005,
    )
    assert ok is True
    assert reason == "ok"


def test_verify_hmac_signature_replay_window_reject() -> None:
    secret = "test-secret"
    timestamp = "1710000000"
    payload = '{"a":1}'
    sig = webhook_security_service.build_expected_signature(secret, timestamp, payload)
    ok, reason = webhook_security_service.verify_hmac_signature(
        secret=secret,
        timestamp=timestamp,
        signature=sig,
        payload=payload,
        tolerance_seconds=10,
        now_epoch_seconds=1710000100,
    )
    assert ok is False
    assert reason == "timestamp_out_of_tolerance"


def test_event_idempotency_key_uses_event_id_then_fallback_hash() -> None:
    key1 = webhook_security_service.build_event_idempotency_key(
        source_system="postback_generic",
        event_id="evt_123",
        payload="x=1",
    )
    key2 = webhook_security_service.build_event_idempotency_key(
        source_system="postback_generic",
        event_id=None,
        payload="x=1",
    )
    assert key1 == "postback_generic:evt_123"
    assert key2.startswith("postback_generic:hash:")
