"""Event schema registry (JSON Schema) tests."""

from __future__ import annotations

import pytest

from app.event_schemas.registry import (
    get_registry_version,
    get_schema_json,
    list_registered_events,
    validate_event,
    validation_errors,
)


def test_manifest_loads_and_lists_events() -> None:
    assert get_registry_version() >= 1
    events = list_registered_events()
    names = {e["name"] for e in events}
    assert "creator_ops.stripe.webhook_envelope" in names
    assert "creator_ops.approval_request.create_payload" in names


def test_stripe_envelope_validates() -> None:
    sample = {
        "id": "evt_test",
        "type": "checkout.session.completed",
        "data": {"object": {"id": "cs_test"}},
    }
    validate_event("creator_ops.stripe.webhook_envelope", sample)
    assert validation_errors("creator_ops.stripe.webhook_envelope", sample) == []


def test_stripe_envelope_rejects_missing_id() -> None:
    bad = {"type": "x", "data": {}}
    errs = validation_errors("creator_ops.stripe.webhook_envelope", bad)
    assert errs


def test_validate_unknown_event_raises() -> None:
    with pytest.raises(KeyError):
        validate_event("unknown.event", {})


def test_get_schema_json_roundtrip() -> None:
    s = get_schema_json("creator_ops.stripe.webhook_envelope")
    assert s is not None
    assert s.get("title") or s.get("$id")


def test_approval_create_schema() -> None:
    ok = {"kind": "payout_review", "title": "x", "payload": {}}
    validate_event("creator_ops.approval_request.create_payload", ok)
    bad = {"kind": "Bad!", "title": "x"}
    assert validation_errors("creator_ops.approval_request.create_payload", bad)
