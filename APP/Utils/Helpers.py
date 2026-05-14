from __future__ import annotations

import re
from typing import Iterable, TypeVar

T = TypeVar("T")


class Helpers:
    @staticmethod
    def fullName(firstName: str | None, lastName: str | None) -> str:
        return " ".join(part.strip() for part in (firstName, lastName) if part and part.strip())

    @staticmethod
    def trimToNull(value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed or None

    @staticmethod
    def normalizeCode(value: str | None) -> str | None:
        trimmed = Helpers.trimToNull(value)
        if trimmed is None:
            return None
        return re.sub(r"\s+", "", trimmed).upper()

    @staticmethod
    def maskEmail(value: str | None) -> str | None:
        normalized = Helpers.trimToNull(value)
        if normalized is None or "@" not in normalized:
            return normalized

        localPart, domain = normalized.split("@", 1)
        if len(localPart) <= 2:
            maskedLocalPart = localPart[0] + "*" * max(len(localPart) - 1, 0)
        else:
            maskedLocalPart = localPart[:2] + "*" * (len(localPart) - 2)
        return f"{maskedLocalPart}@{domain.lower()}"

    @staticmethod
    def distinctList(values: Iterable[T] | None) -> list[T]:
        if values is None:
            return []
        seen: list[T] = []
        for value in values:
            if value is None or value in seen:
                continue
            seen.append(value)
        return seen
