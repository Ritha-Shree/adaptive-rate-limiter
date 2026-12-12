import time
import threading
from abc import ABC, abstractmethod
from collections import deque
from typing import Dict, Tuple


class RateLimiter(ABC):
    @abstractmethod
    def allow_request(self, client_id: str) -> Tuple[bool, int, float]:
        """
        Returns (allowed, remaining_quota, retry_after_seconds)
        """
        pass

    @abstractmethod
    def reset(self) -> None:
        pass


class TokenBucketLimiter(RateLimiter):
    """Allows bursts up to capacity while enforcing a steady refill rate."""

    def __init__(self, capacity: int = 10, refill_rate: float = 5.0):
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.buckets: Dict[str, Tuple[float, float]] = {}
        self.lock = threading.Lock()

    def allow_request(self, client_id: str) -> Tuple[bool, int, float]:
        now = time.monotonic()
        with self.lock:
            tokens, last_updated = self.buckets.get(client_id, (float(self.capacity), now))
            elapsed = now - last_updated
            tokens = min(float(self.capacity), tokens + elapsed * self.refill_rate)

            if tokens >= 1.0:
                tokens -= 1.0
                self.buckets[client_id] = (tokens, now)
                return True, int(tokens), 0.0
            else:
                self.buckets[client_id] = (tokens, now)
                retry_after = (1.0 - tokens) / self.refill_rate
                return False, 0, round(retry_after, 2)

    def reset(self) -> None:
        with self.lock:
            self.buckets.clear()


class SlidingWindowLogLimiter(RateLimiter):
    """Tracks exact request timestamps for strict, boundary-free rate limiting."""

    def __init__(self, max_requests: int = 10, window_seconds: float = 2.0):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.logs: Dict[str, deque] = {}
        self.lock = threading.Lock()

    def allow_request(self, client_id: str) -> Tuple[bool, int, float]:
        now = time.monotonic()
        with self.lock:
            if client_id not in self.logs:
                self.logs[client_id] = deque()

            window = self.logs[client_id]
            while window and now - window[0] >= self.window_seconds:
                window.popleft()

            if len(window) < self.max_requests:
                window.append(now)
                remaining = self.max_requests - len(window)
                return True, remaining, 0.0
            else:
                retry_after = self.window_seconds - (now - window[0])
                return False, 0, round(max(0.01, retry_after), 2)

    def reset(self) -> None:
        with self.lock:
            self.logs.clear()


class FixedWindowCounterLimiter(RateLimiter):
    """Fast, low-memory counter reset at fixed time intervals."""

    def __init__(self, max_requests: int = 10, window_seconds: float = 2.0):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.counters: Dict[str, Tuple[int, int]] = {}
        self.lock = threading.Lock()

    def allow_request(self, client_id: str) -> Tuple[bool, int, float]:
        now = time.monotonic()
        current_window = int(now // self.window_seconds)

        with self.lock:
            win_id, count = self.counters.get(client_id, (current_window, 0))
            if win_id != current_window:
                win_id, count = current_window, 0

            if count < self.max_requests:
                count += 1
                self.counters[client_id] = (win_id, count)
                return True, self.max_requests - count, 0.0
            else:
                window_end = (current_window + 1) * self.window_seconds
                retry_after = window_end - now
                return False, 0, round(max(0.01, retry_after), 2)

    def reset(self) -> None:
        with self.lock:
            self.counters.clear()