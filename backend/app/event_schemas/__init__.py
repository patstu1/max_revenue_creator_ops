"""Event schema registry (JSON Schema) for canonical payloads."""

from app.event_schemas.registry import (
    ValidationError,
    get_registry_version,
    get_schema_json,
    list_registered_events,
    validate_event,
    validation_errors,
)

__all__ = [
    "ValidationError",
    "get_registry_version",
    "get_schema_json",
    "list_registered_events",
    "validate_event",
    "validation_errors",
]
