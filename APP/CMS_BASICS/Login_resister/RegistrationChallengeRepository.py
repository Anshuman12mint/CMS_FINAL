from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from APP.CMS_BASICS.Login_resister.RegistrationChallenge import RegistrationChallenge


class RegistrationChallengeRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save(self, challenge: RegistrationChallenge) -> RegistrationChallenge:
        self.session.add(challenge)
        self.session.flush()
        self.session.refresh(challenge)
        return challenge

    def findActiveByTokenHash(self, tokenHash: str, now: datetime) -> RegistrationChallenge | None:
        statement = (
            select(RegistrationChallenge)
            .where(RegistrationChallenge.tokenHash == tokenHash)
            .where(RegistrationChallenge.expiresAt >= now)
            .where(RegistrationChallenge.consumedAt.is_(None))
            .order_by(RegistrationChallenge.challengeId.desc())
        )
        return self.session.scalar(statement)

    def consume(self, challenge: RegistrationChallenge, consumedAt: datetime) -> None:
        challenge.consumedAt = consumedAt
        self.session.add(challenge)
        self.session.flush()

    def deleteExpired(self, now: datetime) -> None:
        self.session.execute(
            delete(RegistrationChallenge)
            .where(RegistrationChallenge.expiresAt < now)
            .execution_options(synchronize_session=False)
        )

    def count(self) -> int:
        return int(self.session.scalar(select(func.count()).select_from(RegistrationChallenge)) or 0)
