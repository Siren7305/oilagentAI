from __future__ import annotations

from collections import defaultdict, deque
import secrets
import time
from threading import Lock

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBasic, HTTPBasicCredentials, HTTPBearer

from .config import Settings


bearer = HTTPBearer(auto_error=False)
basic = HTTPBasic(auto_error=False)


def require_internal(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    settings: Settings = request.app.state.settings
    if credentials is None or not secrets.compare_digest(credentials.credentials, settings.internal_api_token):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid internal bearer token")


def require_public(request: Request, credentials: HTTPBasicCredentials | None = Depends(basic)):
    settings: Settings = request.app.state.settings
    if not settings.basic_auth_user and not settings.basic_auth_password:
        return
    if not settings.basic_auth_user or not settings.basic_auth_password or credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Basic authentication required",
            headers={"WWW-Authenticate": "Basic"},
        )
    valid = secrets.compare_digest(credentials.username, settings.basic_auth_user) and secrets.compare_digest(
        credentials.password, settings.basic_auth_password
    )
    if not valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Basic authentication",
            headers={"WWW-Authenticate": "Basic"},
        )


class InMemoryRateLimiter:
    def __init__(self):
        self.events: dict[str, deque[float]] = defaultdict(deque)
        self.lock = Lock()

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self.lock:
            bucket = self.events[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                raise HTTPException(status_code=429, detail="Chat rate limit exceeded")
            bucket.append(now)

