#!/usr/bin/env python3
"""CLI entry for make run-engine — JSON on stdout; logs to stderr only if ERROR+."""
from __future__ import annotations

import json
import logging
import sys

import structlog

structlog.configure(
    processors=[
        structlog.processors.add_log_level,
        structlog.dev.ConsoleRenderer(colors=False),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(logging.ERROR),
    logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
    cache_logger_on_first_use=True,
)

from app.database import SyncSessionLocal
from app.services.engine_run_service import run_engine


def main() -> int:
    with SyncSessionLocal() as session:
        out = run_engine(session)
    json.dump(out, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
