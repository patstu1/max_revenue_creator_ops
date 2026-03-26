import pytest

from app.services import provider_registry


@pytest.mark.asyncio
async def test_get_provider_config_typed_coerces_values(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _fake_get_provider_config(_session, _provider_name: str) -> dict:
        return {
            "api_key": "sk-test",
            "model": "gpt-4o-mini",
            "max_tokens": "1234",
            "temperature": "0.42",
        }

    monkeypatch.setattr(provider_registry, "get_provider_config", _fake_get_provider_config)
    cfg = await provider_registry.get_provider_config_typed(None, "openai")
    assert cfg["api_key"] == "sk-test"
    assert cfg["model"] == "gpt-4o-mini"
    assert cfg["max_tokens"] == 1234
    assert cfg["temperature"] == pytest.approx(0.42)


@pytest.mark.asyncio
async def test_validate_provider_requirements_reports_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _fake_get_provider_config_typed(_session, provider_name: str) -> dict:
        if provider_name == "openai":
            return {"api_key": ""}
        return {}

    monkeypatch.setattr(provider_registry, "get_provider_config_typed", _fake_get_provider_config_typed)
    errors = await provider_registry.validate_provider_requirements(None, ["openai"])
    assert any("provider.openai.api_key" in e for e in errors)
