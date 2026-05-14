from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from APP.CMS_BASICS.Login_resister.RefreshToken import RefreshToken


class RefreshTokenRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def findActiveByTokenHash(self, tokenHash: str, now: datetime) -> RefreshToken | None:
        statement = (
            select(RefreshToken)
            .where(RefreshToken.tokenHash == tokenHash)
            .where(RefreshToken.revokedAt.is_(None))
            .where(RefreshToken.expiresAt > now)
        )
        return self.session.scalar(statement)

    def findActiveByUserId(self, userId: int, now: datetime) -> list[RefreshToken]:
        statement = (
            select(RefreshToken)
            .where(RefreshToken.userId == userId)
            .where(RefreshToken.revokedAt.is_(None))
            .where(RefreshToken.expiresAt > now)
            .order_by(RefreshToken.issuedAt.desc())
        )
        return list(self.session.scalars(statement))

    def save(self, refreshToken: RefreshToken) -> RefreshToken:
        self.session.add(refreshToken)
        self.session.flush()
        self.session.refresh(refreshToken)
        return refreshToken

    def revoke(self, refreshToken: RefreshToken, revokedAt: datetime) -> RefreshToken:
        refreshToken.revokedAt = revokedAt
        self.session.add(refreshToken)
        self.session.flush()
        return refreshToken

    def revokeAllForUser(self, userId: int, revokedAt: datetime) -> None:
        activeTokens = self.findActiveByUserId(userId, revokedAt)
        for refreshToken in activeTokens:
            refreshToken.revokedAt = revokedAt
            self.session.add(refreshToken)
        self.session.flush()

    def revokeOlderTokens(self, userId: int, keep: int, revokedAt: datetime) -> None:
        activeTokens = self.findActiveByUserId(userId, revokedAt)
        for refreshToken in activeTokens[keep:]:
            refreshToken.revokedAt = revokedAt
            self.session.add(refreshToken)
        self.session.flush()

    def deleteExpired(self, now: datetime) -> None:
        statement = delete(RefreshToken).where(RefreshToken.expiresAt <= now).execution_options(synchronize_session=False)
        self.session.execute(statement)
        self.session.flush()

    def count(self) -> int:
        return int(self.session.scalar(select(func.count()).select_from(RefreshToken)) or 0)
