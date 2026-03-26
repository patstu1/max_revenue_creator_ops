"""Load JSON Schema definitions from manifest; validate canonical event payloads."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

_DEFINITIONS = Path(__file__).resolve().parent / "definitions"
_MANIFEST_PATH = _DEFINITIONS / "manifest.json"


@lru_cache(maxsize=1)
def _manifest() -> dict[str, Any]:
    raw = _MANIFEST_PATH.read_text(encoding="utf-8")
    return json.loads(raw)


@lru_cache(maxsize=32)
def _schema_for(schema_file: str) -> dict[str, Any]:
    path = _DEFINITIONS / schema_file
    return json.loads(path.read_text(encoding="utf-8"))


def get_registry_version() -> int:
    return int(_manifest().get("version", 1))


def list_registered_events() -> list[dict[str, Any]]:
    """Return manifest entries (name, version, description, schema_file)."""
    m = _manifest()
    out: list[dict[str, Any]] = []
    for e in m.get("events", []):
        out.append(
            {
                "name": e["name"],
                "version": e.get("version", 1),
                "description": e.get("description", ""),
                "schema_file": e["schema_file"],
            }
        )
    return out


def get_schema_json(event_name: str) -> dict[str, Any] | None:
    """Return the resolved JSON Schema dict for an event name, or None."""
    for e in _manifest().get("events", []):
        if e["name"] == event_name:
            return _schema_for(e["schema_file"])
    return None


def validate_event(event_name: str, instance: Any) -> None:
    """
    Validate instance against the registered schema. Raises jsonschema.ValidationError.
    """
    schema = get_schema_json(event_name)
    if schema is None:
        raise KeyError(f"Unknown event schema: {event_name}")
    Draft202012Validator(schema).validate(instance)


def validation_errors(event_name: str, instance: Any) -> list[str]:
    """Return human-readable validation messages; empty if valid."""
    schema = get_schema_json(event_name)
    if schema is None:
        return [f"Unknown event schema: {event_name}"]
    validator = Draft202012Validator(schema)
    return sorted({f"{list(e.path)}: {e.message}" for e in validator.iter_errors(instance)})


__all__ = [
    "get_registry_version",
    "list_registered_events",
    "get_schema_json",
    "validate_event",
    "validation_errors",
    "ValidationError",
]
