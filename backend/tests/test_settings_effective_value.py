from types import SimpleNamespace

from app.services import settings_crypto
from app.services.settings_service import _is_masked, get_effective_value, mask_secret_value


def test_masked_detection():
    assert _is_masked({"api_key": "\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022abcd"}) is True
    assert _is_masked({"api_key": "plain"}) is False


def test_get_effective_plain():
    s = SimpleNamespace(
        key="k",
        value={"enabled": True},
        category="c",
        is_secret=False,
        encrypted_value=None,
    )
    assert get_effective_value(s) == {"enabled": True}


def test_get_effective_encrypted():
    plain = {"value": "secret-token"}
    enc = settings_crypto.encrypt_json_payload(plain)
    s = SimpleNamespace(
        key="k",
        value={"_encrypted": True},
        category="c",
        encrypted_value=enc,
        is_secret=True,
    )
    assert get_effective_value(s) == plain


def test_mask_secret_value():
    m = mask_secret_value({"token": "mysecretvalue"})
    assert "\u2022" in m["token"]
    assert m["token"].endswith("alue")
