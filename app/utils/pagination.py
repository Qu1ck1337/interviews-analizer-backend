from __future__ import annotations

from math import ceil
from typing import Iterable, Sequence, Tuple, TypeVar

T = TypeVar("T")


def paginate(sequence: Sequence[T], page: int, page_size: int) -> Tuple[Sequence[T], int]:
    total = len(sequence)
    if page < 1:
        page = 1
    start = (page - 1) * page_size
    end = start + page_size
    return sequence[start:end], total


def total_pages(total_items: int, page_size: int) -> int:
    if page_size <= 0:
        return 0
    return ceil(total_items / page_size)
