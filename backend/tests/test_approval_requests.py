"""Integration tests for human approval queue (requires seeded owner user)."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app

OWNER_EMAIL = "owner@creatorops.local"
OWNER_PASSWORD = "owner1234!"


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_create_list_get_approve() -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        login = await ac.post(
            "/api/auth/login",
            json={"email": OWNER_EMAIL, "password": OWNER_PASSWORD},
        )
        if login.status_code != 200:
            pytest.skip("requires seeded owner user (run seed.py)")
        token = login.json()["access_token"]
        h = _auth(token)

        r = await ac.post(
            "/api/approval-requests",
            json={
                "kind": "payout_review",
                "title": "Approve Q1 payout batch",
                "payload": {"batch_id": "test-1"},
            },
            headers=h,
        )
        assert r.status_code == 201, r.text
        data = r.json()
        rid = data["id"]
        assert data["status"] == "pending"
        assert data["kind"] == "payout_review"

        listed = await ac.get("/api/approval-requests", headers=h)
        assert listed.status_code == 200
        body = listed.json()
        assert body["total"] >= 1
        ids = {item["id"] for item in body["items"]}
        assert rid in ids

        one = await ac.get(f"/api/approval-requests/{rid}", headers=h)
        assert one.status_code == 200
        assert one.json()["id"] == rid

        ok = await ac.post(
            f"/api/approval-requests/{rid}/approve",
            json={"comment": "lgtm"},
            headers=h,
        )
        assert ok.status_code == 200
        assert ok.json()["status"] == "approved"
        assert ok.json()["reviewer_comment"] == "lgtm"


@pytest.mark.asyncio
async def test_reject_flow() -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        login = await ac.post(
            "/api/auth/login",
            json={"email": OWNER_EMAIL, "password": OWNER_PASSWORD},
        )
        if login.status_code != 200:
            pytest.skip("requires seeded owner user (run seed.py)")
        h = _auth(login.json()["access_token"])

        r = await ac.post(
            "/api/approval-requests",
            json={"kind": "test_reject", "title": "Reject me"},
            headers=h,
        )
        assert r.status_code == 201
        rid = r.json()["id"]

        rej = await ac.post(
            f"/api/approval-requests/{rid}/reject",
            json={"comment": "no"},
            headers=h,
        )
        assert rej.status_code == 200
        assert rej.json()["status"] == "rejected"


@pytest.mark.asyncio
async def test_cancel_flow() -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        login = await ac.post(
            "/api/auth/login",
            json={"email": OWNER_EMAIL, "password": OWNER_PASSWORD},
        )
        if login.status_code != 200:
            pytest.skip("requires seeded owner user (run seed.py)")
        h = _auth(login.json()["access_token"])

        r = await ac.post(
            "/api/approval-requests",
            json={"kind": "cancel_test", "title": "Cancel me"},
            headers=h,
        )
        rid = r.json()["id"]

        c = await ac.post(f"/api/approval-requests/{rid}/cancel", headers=h)
        assert c.status_code == 200
        assert c.json()["status"] == "cancelled"


@pytest.mark.asyncio
async def test_invalid_kind_validation() -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        login = await ac.post(
            "/api/auth/login",
            json={"email": OWNER_EMAIL, "password": OWNER_PASSWORD},
        )
        if login.status_code != 200:
            pytest.skip("requires seeded owner user (run seed.py)")
        h = _auth(login.json()["access_token"])

        r = await ac.post(
            "/api/approval-requests",
            json={"kind": "Bad Kind!", "title": "x"},
            headers=h,
        )
        assert r.status_code == 422
