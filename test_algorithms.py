import time
from algorithms import TokenBucketLimiter, SlidingWindowLogLimiter, FixedWindowCounterLimiter


def test_token_bucket_burst_and_refill():
    limiter = TokenBucketLimiter(capacity=3, refill_rate=10.0)
    assert limiter.allow_request("u1")[0] is True
    assert limiter.allow_request("u1")[0] is True
    assert limiter.allow_request("u1")[0] is True
    assert limiter.allow_request("u1")[0] is False

    time.sleep(0.15)
    assert limiter.allow_request("u1")[0] is True


def test_sliding_window_strict_limit():
    limiter = SlidingWindowLogLimiter(max_requests=2, window_seconds=0.3)
    assert limiter.allow_request("u1")[0] is True
    assert limiter.allow_request("u1")[0] is True
    assert limiter.allow_request("u1")[0] is False

    time.sleep(0.35)
    assert limiter.allow_request("u1")[0] is True


def test_fixed_window_reset():
    limiter = FixedWindowCounterLimiter(max_requests=2, window_seconds=0.3)
    assert limiter.allow_request("u1")[0] is True
    assert limiter.allow_request("u1")[0] is True
    assert limiter.allow_request("u1")[0] is False

    time.sleep(0.35)
    assert limiter.allow_request("u1")[0] is True