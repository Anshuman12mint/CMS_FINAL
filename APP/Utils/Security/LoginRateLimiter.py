from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from threading import Lock

from fastapi import HTTPException, status

from APP.Utils.Config.AppConfig import getSettings, utcNow


@dataclass
class AttemptWindow:
    failures: deque[datetime] = field(default_factory=deque)
    lockedUntil: datetime | None = None


class LoginRateLimiter:
    def __init__(self) -> None:
        self.lock = Lock()
        self.windows: dict[str, AttemptWindow] = {}

    def ensureAllowed(self, key: str) -> None:
        settings = getSettings()
        with self.lock:
            now = utcNow()
            window = self.windows.get(key)
            if window is None:
                return
            self._trim(window, now)
            if window.lockedUntil is not None and window.lockedUntil > now:
                secondsRemaining = int((window.lockedUntil - now).total_seconds())
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Too many failed login attempts. Try again in {max(secondsRemaining, 1)} seconds",
                )
            if window.lockedUntil is not None and window.lockedUntil <= now:
                window.lockedUntil = None
                if not window.failures:
                    self.windows.pop(key, None)

    def recordFailure(self, key: str) -> None:
        settings = getSettings()
        with self.lock:
            now = utcNow()
            window = self.windows.setdefault(key, AttemptWindow())
            self._trim(window, now)
            window.failures.append(now)
            if len(window.failures) >= settings.loginRateLimitMaxAttempts:
                window.lockedUntil = now + timedelta(seconds=settings.loginRateLimitLockoutSeconds)
                window.failures.clear()

    def recordSuccess(self, key: str) -> None:
        with self.lock:
            self.windows.pop(key, None)

    def reset(self) -> None:
        with self.lock:
            self.windows.clear()

    def _trim(self, window: AttemptWindow, now: datetime) -> None:
        cutoff = now - timedelta(seconds=getSettings().loginRateLimitWindowSeconds)
        while window.failures and window.failures[0] < cutoff:
            window.failures.popleft()


loginRateLimiter = LoginRateLimiter()
