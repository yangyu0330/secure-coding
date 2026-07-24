"""Bounded per-user sliding-window message limiter."""

from __future__ import annotations

from collections import OrderedDict, deque
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    import uuid
    from collections.abc import Callable

MAX_MESSAGES: Final = 5
WINDOW_SECONDS: Final = 10.0
MAX_TRACKED_USERS: Final = 10_000


class MessageRateLimiter:
    """Maintain bounded mutable timestamp windows for connected users."""

    def __init__(self, clock: Callable[[], float]) -> None:
        """Create an empty limiter driven by the supplied clock."""
        self._clock = clock
        self._windows: OrderedDict[uuid.UUID, deque[float]] = OrderedDict()

    def allow(self, user_id: uuid.UUID) -> bool:
        """Consume one allowance if the user's window has capacity."""
        now = self._clock()
        timestamps = self._windows.setdefault(user_id, deque())
        cutoff = now - WINDOW_SECONDS
        while timestamps and timestamps[0] <= cutoff:
            _ = timestamps.popleft()
        self._windows.move_to_end(user_id)
        if len(timestamps) >= MAX_MESSAGES:
            return False
        timestamps.append(now)
        while len(self._windows) > MAX_TRACKED_USERS:
            _ = self._windows.popitem(last=False)
        return True
