"""Bounded in-process IP login-attempt limiting."""

from __future__ import annotations

from collections import OrderedDict, deque
from datetime import datetime, timedelta
from typing import Final

IP_LIMIT_CAPACITY: Final = 1_024
IP_LIMIT_ATTEMPTS: Final = 20
IP_LIMIT_WINDOW: Final = timedelta(minutes=15)


class IpRateLimiter:
    """Track recent failures with bounded mutable storage."""

    def __init__(
        self,
        capacity: int = IP_LIMIT_CAPACITY,
        attempts: int = IP_LIMIT_ATTEMPTS,
        window: timedelta = IP_LIMIT_WINDOW,
    ) -> None:
        """Configure bounded capacity, ceiling, and window."""
        self._capacity = capacity
        self._attempts = attempts
        self._window = window
        self._entries: OrderedDict[str, deque[datetime]] = OrderedDict()

    def allows(self, ip_address: str, now: datetime) -> bool:
        """Return whether an IP remains below the attempt ceiling."""
        attempts = self._active_attempts(ip_address, now)
        return len(attempts) < self._attempts

    def record_failure(self, ip_address: str, now: datetime) -> None:
        """Record a failed attempt while evicting the oldest IP if full."""
        attempts = self._active_attempts(ip_address, now)
        attempts.append(now)
        self._entries.move_to_end(ip_address)
        if len(self._entries) > self._capacity:
            _ = self._entries.popitem(last=False)

    def clear(self, ip_address: str) -> None:
        """Forget failures after a successful login."""
        _ = self._entries.pop(ip_address, None)

    def _active_attempts(self, ip_address: str, now: datetime) -> deque[datetime]:
        cutoff = now - self._window
        attempts = self._entries.setdefault(ip_address, deque())
        while attempts and attempts[0] <= cutoff:
            _ = attempts.popleft()
        return attempts
