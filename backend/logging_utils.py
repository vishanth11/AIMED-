"""Structured audit and operational logging (never logs secrets, tokens, or raw file content)."""

from __future__ import annotations

import json
import logging
import os
from typing import Any


def get_logger(name: str = "aimed.backend") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    level = os.environ.get("AIMED_LOG_LEVEL", "INFO").upper()
    logger.setLevel(getattr(logging, level, logging.INFO))
    return logger


def log_event(logger: logging.Logger, event: str, **fields: Any) -> None:
    """Emit a structured JSON log record while scrubbing sensitive keys."""
    scrubbed = {}
    for k, v in fields.items():
        lk = k.lower()
        if any(s in lk for s in ("password", "token", "secret", "authorization", "raw_bytes")):
            scrubbed[k] = "[REDACTED]"
        else:
            scrubbed[k] = v
    payload = {"event": event, **scrubbed}
    logger.info(json.dumps(payload, default=str))
