"""Zero-dependency retry policies and circuit breaker for Python."""

from smart_retry.core import (
    CircuitBreaker,
    CircuitOpenError,
    RetryExhaustedError,
    async_retry,
    compute_delay,
    retry,
)

__version__ = "1.0.0"
__all__ = [
    "CircuitBreaker",
    "CircuitOpenError",
    "RetryExhaustedError",
    "async_retry",
    "compute_delay",
    "retry",
]
