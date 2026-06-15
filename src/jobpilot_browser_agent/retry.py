from __future__ import annotations

import time
from collections.abc import Callable
from typing import TypeVar


T = TypeVar("T")


def retry_call(
    fn: Callable[[], T],
    *,
    attempts: int = 3,
    base_delay: float = 0.5,
    retry_exceptions: tuple[type[BaseException], ...] = (TimeoutError, ConnectionError),
) -> T:
    if attempts < 1:
        raise ValueError("attempts must be >= 1")

    last_error: BaseException | None = None
    for index in range(attempts):
        try:
            return fn()
        except retry_exceptions as exc:
            last_error = exc
            if index == attempts - 1:
                break
            time.sleep(base_delay * (2**index))
    assert last_error is not None
    raise last_error
