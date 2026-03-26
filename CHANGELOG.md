# Changelog

## Unreleased

### PR-1 - Boot-Strap Safety and Provider Unification
- Added production safety flags and environment mode handling in `backend/app/config.py`:
  - `APP_ENV`
  - `ALLOW_SIMULATION_PUBLISH`
  - `LEGACY_DUAL_WRITE`
  - `WEBHOOK_VERIFY_STRICT`
- Enforced production publishing safety in `backend/app/services/posting_service.py`:
  - blocks simulation when `APP_ENV=prod`
  - requires configured real publisher webhook in production
- Enforced non-stub publisher usage in production in `backend/app/services/publisher_bridge_service.py`.
- Added typed provider accessor and runtime provider requirement validation in `backend/app/services/provider_registry.py`:
  - `get_provider_config_typed`
  - `validate_provider_requirements`
- Added startup validation in `backend/app/main.py`:
  - production hard-stop for unsafe publish config
  - provider requirement validation for OpenAI config
- Refactored OpenAI consumers to use typed provider config:
  - `backend/app/services/content_generation.py`
  - `backend/app/services/hook_mutation_engine.py`
  - `backend/app/services/product_generation_service.py`
  - `backend/app/services/tts_service.py`
- Updated `.env.example` with new flags and defaults.
- Added tests:
  - `backend/tests/test_publish_safety.py`
  - `backend/tests/test_provider_registry_typed.py`
