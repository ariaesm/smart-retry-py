# smart-retry-py

[![CI](https://github.com/ariaesm/smart-retry-py/actions/workflows/ci.yml/badge.svg)](https://github.com/ariaesm/smart-retry-py/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](#)

A **zero-dependency Python resilience toolkit** providing synchronous and asynchronous retry decorators with exponential backoff, jitter strategies, observability hooks, and a lightweight circuit breaker.

## Why Use It?

When calling external APIs, LLM endpoints, webhooks, or databases, naive retries cause thundering herds. `smart-retry-py` gives you clean, predictable backoff with zero external packages.

## Quickstart

### Install locally / via pip

```bash
pip install git+https://github.com/ariaesm/smart-retry-py.git
```

### Synchronous Retry

```python
from smart_retry import retry, RetryExhaustedError

@retry(
    max_attempts=4,
    base_delay=0.5,
    max_delay=10.0,
    jitter="full",  # "none" | "full" | "equal"
    retry_on=(TimeoutError, ConnectionError),
    on_retry=lambda attempt, err, delay: print(f"Retry #{attempt} in {delay:.2f}s: {err}"),
)
def fetch_profile(user_id: str) -> dict:
    ...
```

### Async Retry

```python
from smart_retry import async_retry

@async_retry(max_attempts=3, base_delay=0.25, jitter="equal")
async def call_llm(prompt: str) -> str:
    ...
```

### Circuit Breaker

```python
from smart_retry import CircuitBreaker, CircuitOpenError

breaker = CircuitBreaker(failure_threshold=5, recovery_timeout=30.0)

try:
    data = breaker.call(fetch_profile, "42")
except CircuitOpenError:
    data = {"fallback": True}
```

## API Reference

| Symbol | Purpose |
| :--- | :--- |
| `@retry(...)` | Sync decorator with configurable backoff, jitter, `retry_on`, `on_retry`, `sleep_fn` |
| `@async_retry(...)` | Async counterpart using `asyncio.sleep` |
| `compute_delay(...)` | Pure function returning backoff delay for a 1-indexed attempt |
| `CircuitBreaker` | Three-state (`closed`, `open`, `half-open`) failure guard |
| `RetryExhaustedError` | Raised with `.attempts` and `.last_error` after final failure |

## Running Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## License

MIT © Aria Esmaeilzadeh
