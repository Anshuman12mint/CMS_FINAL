from __future__ import annotations

from datetime import timedelta
from typing import Any

import jwt

from APP.Utils.Config.AppConfig import getSettings, utcNow


class JwtUtil:
    def __init__(self) -> None:
        self.settings = getSettings()

    def generateToken(self, loginId: str, role: str) -> str:
        now = utcNow()
        payload = {
            "sub": loginId,
            "role": role,
            "iss": self.settings.jwtIssuer,
            "aud": self.settings.jwtAudience,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=self.settings.jwtExpirationMinutes)).timestamp()),
        }
        return jwt.encode(payload, self.settings.jwtSecret, algorithm="HS256")

    def extractLoginId(self, token: str) -> str:
        return self.parseClaims(token).get("sub", "")

    def extractUsername(self, token: str) -> str:
        return self.extractLoginId(token)

    def isTokenValid(self, token: str, expectedLoginId: str) -> bool:
        claims = self.parseClaims(token)
        return claims.get("sub") == expectedLoginId

    def parseClaims(self, token: str) -> dict[str, Any]:
        return jwt.decode(
            token,
            self.settings.jwtSecret,
            algorithms=["HS256"],
            audience=self.settings.jwtAudience,
            issuer=self.settings.jwtIssuer,
            leeway=self.settings.jwtLeewaySeconds,
        )
