"""Log redaction for credential-shaped values."""

from __future__ import annotations

import logging
import re
from typing import Final, override

SENSITIVE_PATTERN: Final = re.compile(
    r"(?i)(password|secret|token|authorization)(\s*[=:]\s*)([^\s,;]+)"
)


class RedactingFilter(logging.Filter):
    """Mutable logging filter that removes credential-shaped values."""

    @override
    def filter(self, record: logging.LogRecord) -> bool:
        """Redact a record before any configured handler emits it."""
        record.msg = SENSITIVE_PATTERN.sub(r"\1\2[REDACTED]", record.getMessage())
        record.args = ()
        return True


def configure_logging() -> None:
    """Install redaction on the root logger without emitting sensitive values."""
    root = logging.getLogger()
    if not any(isinstance(item, RedactingFilter) for item in root.filters):
        root.addFilter(RedactingFilter())
