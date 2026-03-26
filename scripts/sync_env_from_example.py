#!/usr/bin/env python3
"""Append any KEY= from .env.example that is missing from .env (does not overwrite values)."""
from __future__ import annotations

import pathlib
import re
import sys


def parse_lines(path: pathlib.Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, _, rest = s.partition("=")
        k = k.strip()
        if k and re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", k):
            out[k] = line
    return out


def main() -> int:
    root = pathlib.Path(__file__).resolve().parent.parent
    env_path = root / ".env"
    ex_path = root / ".env.example"
    if not ex_path.exists():
        return 0
    if not env_path.exists():
        return 0
    have = parse_lines(env_path)
    example = parse_lines(ex_path)
    missing = [example[k] for k in sorted(example.keys()) if k not in have]
    if not missing:
        return 0
    block = "\n# --- synced from .env.example (new keys; review and fill secrets) ---\n"
    block += "\n".join(missing) + "\n"
    env_path.write_text(env_path.read_text(encoding="utf-8").rstrip() + block, encoding="utf-8")
    print(f"    Added {len(missing)} missing key(s) from .env.example → .env")
    return 0


if __name__ == "__main__":
    sys.exit(main())
