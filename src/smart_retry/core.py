"""Sync/async retry decorators with exponential backoff, jitter, and circuit breaker."""

from __future__ import annotations

import asyncio
import functools
import random
import time
from typing import Any, Callable, Optional, Tuple, Type, TypeVar

F = TypeVar("F", bound=Callable[..., Any])


class RetryExhaustedError(RuntimeError):
    """Raised when all retry attempts fail."""

    def __init__(self, attempts: int, last_error: BaseException) -> None:
        super().__init__(f"Failed after {attempts} attempt(s): {last_error}")
        self.attempts = attempts
        self.last_error = last_error


class CircuitOpenError(RuntimeError):
    """Raised when a call is blocked because the circuit breaker is open."""


def compute_delay(
    attempt: int,
    base_delay: float = 0.5,
    max_delay: float = 30.0,
    factor: float = 2.0,
    jitter: str = "full",
) -> float:
    """Calculate backoff delay for a 1-indexed retry attempt.

    jitter modes:
      - 'none': deterministic exponential backoff
      - 'full': uniform random in [0, exp_delay]
      - 'equal': half fixed + half random in [exp_delay/2, exp_delay]
    """
    exp = min(max_delay, base_delay * (factor ** max(0, attempt - 1)))
    if jitter == "none":
        return exp
    if jitter == "equal":
        return (exp / 2.0) + random.uniform(0.0, exp / 2.0)
    if jitter == "full":
        return random.uniform(0.0, exp)
    raise ValueError(f"Unsupported jitter mode: {jitter!r}")


class CircuitBreaker:
    """Simple three-state circuit breaker (closed -> open -> half-open)."""

    def __init__(self, failure_threshold: int = 5, recovery_timeout: float = 30.0) -> None:
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.opened_at: Optional[float] = None

    @property
    def state(self) -> str:
        if self.opened_at is None:
            return "closed"
        if (time.monotonic() - self.opened_at) >= self.recovery_timeout:
            return "half-open"
        return "open"

    def allow_request(self) -> bool:
        return self.state != "open"

    def record_success(self) -> None:
        self.failure_count = 0
        self.opened_at = None

    def record_failure(self) -> None:
        self.failure_count += 1
        if self.failure_count >= self.failure_threshold:
            self.opened_at = time.monotonic()

    def call(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        if not self.allow_request():
            raise CircuitOpenError("Circuit breaker is open")
        try:
            result = fn(*args, **kwargs)
        except Exception:
            self.record_failure()
            raise
        self.record_success()
        return result


def retry(
    max_attempts: int = 3,
    base_delay: float = 0.5,
    max_delay: float = 30.0,
    factor: float = 2.0,
    jitter: str = "full",
    retry_on: Tuple[Type[BaseException], ...] = (Exception,),
    on_retry: Optional[Callable[[int, BaseException, float], None]] = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Callable[[F], F]:
    """Decorator to retry a synchronous function with exponential backoff."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exc: Optional[BaseException] = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except retry_on as exc:
                    last_exc = exc
                    if attempt == max_attempts:
                        raise RetryExhaustedError(attempt, exc) from exc
                    delay = compute_delay(attempt, base_delay, max_delay, factor, jitter)
                    if on_retry is not None:
                        on_retry(attempt, exc, delay)
                    sleep_fn(delay)
            raise RetryExhaustedError(max_attempts, last_exc or RuntimeError("Unknown error"))

        return wrapper  # type: ignore[return-value]

    return decorator


def async_retry(
    max_attempts: int = 3,
    base_delay: float = 0.5,
    max_delay: float = 30.0,
    factor: float = 2.0,
    jitter: str = "full",
    retry_on: Tuple[Type[BaseException], ...] = (Exception,),
    on_retry: Optional[Callable[[int, BaseException, float], None]] = None,
) -> Callable[[F], F]:
    """Decorator to retry an async coroutine function with exponential backoff."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")

    def decorator(func: F) -> F:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exc: Optional[BaseException] = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except retry_on as exc:
                    last_exc = exc
                    if attempt == max_attempts:
                        raise RetryExhaustedError(attempt, exc) from exc
                    delay = compute_delay(attempt, base_delay, max_delay, factor, jitter)
                    if on_retry is not None:
                        on_retry(attempt, exc, delay)
                    await asyncio.sleep(delay)
            raise RetryExhaustedError(max_attempts, last_exc or RuntimeError("Unknown error"))

        return wrapper  # type: ignore[return-value]

    return decorator
