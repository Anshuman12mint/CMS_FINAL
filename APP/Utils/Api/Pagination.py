from __future__ import annotations

from math import ceil
from typing import Generic, Sequence, TypeVar

from pydantic import BaseModel, ConfigDict, Field


T = TypeVar("T")


class PageResponse(BaseModel, Generic[T]):
    model_config = ConfigDict(from_attributes=True)

    items: list[T]
    page: int
    pageSize: int
    totalItems: int
    totalPages: int


class PageQuery(BaseModel):
    page: int = Field(default=1, ge=1)
    pageSize: int = Field(default=25, ge=1, le=100)


def paginateItems(items: Sequence[T], page: int, pageSize: int) -> PageResponse[T]:
    totalItems = len(items)
    totalPages = max(1, ceil(totalItems / pageSize)) if pageSize > 0 else 1
    start = (page - 1) * pageSize
    end = start + pageSize
    return PageResponse[T](
        items=list(items[start:end]),
        page=page,
        pageSize=pageSize,
        totalItems=totalItems,
        totalPages=totalPages,
    )
