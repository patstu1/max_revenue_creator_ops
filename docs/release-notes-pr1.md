# Release Notes - PR-1 Boot-Strap Safety and Provider Unification

## Summary
PR-1 hardens runtime startup and publishing safety by enforcing production-safe publishing behavior and normalizing provider configuration access for OpenAI-dependent services.

## Included Changes
- Added runtime mode and hardening flags:
  - `APP_ENV`
  - `ALLOW_SIMULATION_PUBLISH`
  - `LEGACY_DUAL_WRITE`
  - `WEBHOOK_VERIFY_STRICT`
- Production guardrails now block:
  - simulation publishing in production
  - stub provider use in production
  - production startup with missing publisher webhook when real publishing is required
- Added typed provider config accessor:
  - `get_provider_config_typed()`
  - `validate_provider_requirements()`
- Refactored OpenAI/TTS consumers to use typed provider config.
- Added startup provider validation for required providers (`openai`).
- Added test coverage for:
  - simulation blocked in production
  - stub adapter blocked in production
  - provider typed config coercion and required-setting validation

## Ops Notes
- New `.env` keys must be set in all environments:
  - `APP_ENV`
  - `ALLOW_SIMULATION_PUBLISH`
  - `LEGACY_DUAL_WRITE`
  - `WEBHOOK_VERIFY_STRICT`
- Production defaults:
  - `APP_ENV=prod`
  - `ALLOW_SIMULATION_PUBLISH=false`
  - `REVENUE_LOOP_PUBLISHING_REQUIRE_REAL=true`
  - `REVENUE_LOOP_PUBLISHER_PROVIDER=buffer`
