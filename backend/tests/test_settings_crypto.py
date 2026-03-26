from app.services.settings_crypto import decrypt_json_payload, encrypt_json_payload


def test_encrypt_roundtrip():
    data = {"token": "abc123", "nested": {"x": 1}}
    enc = encrypt_json_payload(data)
    assert enc != str(data)
    out = decrypt_json_payload(enc)
    assert out == data
