"""Log redaction for credential-shaped values."""

from __future__ import annotations

import logging
import re
from typing import Final, override

SENSITIVE_KEY_PATTERN: Final = (
    r"(?i)\b([a-z0-9_]*(?:password|secret|token|authorization|session|csrf)"
)
SENSITIVE_VALUE_PATTERN: Final = (
    r"[a-z0-9_]*)(\s*[=:]\s*)(?:(?:bearer|basic)\s+)?([^\s,;]+)"
)
SENSITIVE_PATTERN: Final = re.compile(f"{SENSITIVE_KEY_PATTERN}{SENSITIVE_VALUE_PATTERN}")


class RedactingFilter(logging.Filter):
    """Mutable logging filter that removes credential-shaped values."""

    @override
    def filter(self, record: logging.LogRecord) -> bool:
        """Redact a record before any configured handler emits it."""
        record.msg = SENSITIVE_PATTERN.sub(r"\1\2[REDACTED]", record.getMessage())
        record.args = ()
        return True


def configure_logging() -> None:
    """Install redaction on every configured root handler."""
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(level=logging.INFO)
    for handler in root.handlers:
        if not any(isinstance(item, RedactingFilter) for item in handler.filters):
            handler.addFilter(RedactingFilter())
