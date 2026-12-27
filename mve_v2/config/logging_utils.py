"""Structured logging and strict secret redaction utilities."""

from __future__ import annotations

import logging
import os
import re

_SECRET_ENV_NAMES = (
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "FAL_KEY",
    "PEXELS_API_KEY",
    "PIXABAY_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "REPLICATE_API_TOKEN",
    "ELEVENLABS_API_KEY",
    "HF_TOKEN",
    "HEYGEN_API_KEY",
    "RUNWAY_API_SECRET",
)

_PATTERNS = [
    (re.compile(r"(AIza[0-9A-Za-z\-_]{20,})"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"(sk-[0-9A-Za-z\-_]{16,})"), "[REDACTED_API_KEY]"),
    (re.compile(r"(Bearer\s+[0-9A-Za-z\-_.=:+/]{8,})", re.IGNORECASE), "Bearer [REDACTED]"),
    (re.compile(r"([?&](?:api_key|key|token|auth)=)([^&\s]+)", re.IGNORECASE), r"\1[REDACTED]"),
]


def redact_secrets(text: str) -> str:
    """Strip any active API key environment values or common token patterns from text."""
    if not text:
        return text
    cleaned = str(text)
    for name in _SECRET_ENV_NAMES:
        val = os.environ.get(name, "").strip()
        if val and len(val) >= 6:
            cleaned = cleaned.replace(val, f"[REDACTED:{name}]")
    for pat, repl in _PATTERNS:
        cleaned = pat.sub(repl, cleaned)
    return cleaned


class SecretRedactorFilter(logging.Filter):
    """Logging filter that guarantees credentials never appear in log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(redact_secrets(a) if isinstance(a, str) else a for a in record.args)
            elif isinstance(record.args, dict):
                record.args = {
                    k: redact_secrets(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


def get_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter("[%(asctime)s] %(levelname)s %(name)s: %(message)s", "%H:%M:%S")
        handler.setFormatter(formatter)
        handler.addFilter(SecretRedactorFilter())
        logger.addHandler(handler)
    elif not any(isinstance(f, SecretRedactorFilter) for f in logger.filters):
        logger.addFilter(SecretRedactorFilter())
    return logger
