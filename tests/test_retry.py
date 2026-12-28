import asyncio
import unittest

from smart_retry import (
    CircuitBreaker,
    CircuitOpenError,
    RetryExhaustedError,
    async_retry,
    compute_delay,
    retry,
)


class TestSmartRetry(unittest.TestCase):
    def test_retry_succeeds_on_third_attempt(self):
        calls = {"n": 0}
        delays = []

        @retry(max_attempts=3, base_delay=0.1, jitter="none", sleep_fn=delays.append)
        def flaky():
            calls["n"] += 1
            if calls["n"] < 3:
                raise ConnectionError("temp failure")
            return "ok"

        self.assertEqual(flaky(), "ok")
        self.assertEqual(calls["n"], 3)
        self.assertEqual(delays, [0.1, 0.2])

    def test_retry_exhausted(self):
        @retry(max_attempts=2, base_delay=0.0, jitter="none", sleep_fn=lambda _: None)
        def always_fail():
            raise ValueError("boom")

        with self.assertRaises(RetryExhaustedError) as ctx:
            always_fail()
        self.assertEqual(ctx.exception.attempts, 2)

    def test_non_matching_exception_not_retried(self):
        calls = {"n": 0}

        @retry(max_attempts=3, retry_on=(ConnectionError,), sleep_fn=lambda _: None)
        def bad_input():
            calls["n"] += 1
            raise KeyError("nope")

        with self.assertRaises(KeyError):
            bad_input()
        self.assertEqual(calls["n"], 1)

    def test_compute_delay_modes(self):
        self.assertEqual(compute_delay(3, base_delay=1.0, factor=2.0, max_delay=10.0, jitter="none"), 4.0)
        self.assertLessEqual(compute_delay(10, base_delay=1.0, factor=2.0, max_delay=5.0, jitter="full"), 5.0)
        d = compute_delay(2, base_delay=2.0, factor=2.0, max_delay=10.0, jitter="equal")
        self.assertTrue(2.0 <= d <= 4.0)

    def test_circuit_breaker(self):
        cb = CircuitBreaker(failure_threshold=2, recovery_timeout=60.0)
        self.assertEqual(cb.state, "closed")
        for _ in range(2):
            with self.assertRaises(RuntimeError):
                cb.call(lambda: (_ for _ in ()).throw(RuntimeError("down")))
        self.assertEqual(cb.state, "open")
        with self.assertRaises(CircuitOpenError):
            cb.call(lambda: "ok")
        cb.record_success()
        self.assertEqual(cb.state, "closed")

    def test_async_retry(self):
        calls = {"n": 0}

        @async_retry(max_attempts=3, base_delay=0.0, jitter="none")
        async def flaky_async():
            calls["n"] += 1
            if calls["n"] < 2:
                raise TimeoutError("slow")
            return 42

        self.assertEqual(asyncio.run(flaky_async()), 42)
        self.assertEqual(calls["n"], 2)


if __name__ == "__main__":
    unittest.main()
