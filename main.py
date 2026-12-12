import time
import threading
from collections import deque
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from algorithms import (
    TokenBucketLimiter,
    SlidingWindowLogLimiter,
    FixedWindowCounterLimiter,
)

app = FastAPI(title="Adaptive API Rate-Limiter")
app.mount("/static", StaticFiles(directory="static"), name="static")


class ConfigUpdate(BaseModel):
    algorithm: str
    limit: int
    window_or_rate: float


class GatewayState:
    def __init__(self):
        self.lock = threading.Lock()
        self.algorithm_name = "token_bucket"
        self.limit = 15
        self.window_or_rate = 8.0
        self.limiter = TokenBucketLimiter(capacity=self.limit, refill_rate=self.window_or_rate)

        self.total_allowed = 0
        self.total_blocked = 0
        self.latencies_ms = deque(maxlen=500)

    def update_config(self, algo: str, limit: int, window_or_rate: float):
        with self.lock:
            self.algorithm_name = algo
            self.limit = limit
            self.window_or_rate = window_or_rate
            if algo == "token_bucket":
                self.limiter = TokenBucketLimiter(capacity=limit, refill_rate=window_or_rate)
            elif algo == "sliding_window":
                self.limiter = SlidingWindowLogLimiter(max_requests=limit, window_seconds=window_or_rate)
            elif algo == "fixed_window":
                self.limiter = FixedWindowCounterLimiter(max_requests=limit, window_seconds=window_or_rate)
            self.total_allowed = 0
            self.total_blocked = 0
            self.latencies_ms.clear()


state = GatewayState()


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if not request.url.path.startswith("/api/"):
        return await call_next(request)

    start = time.perf_counter()
    client_id = request.headers.get("X-Client-ID", "default-client")
    allowed, remaining, retry_after = state.limiter.allow_request(client_id)

    if not allowed:
        elapsed_ms = (time.perf_counter() - start) * 1000
        with state.lock:
            state.total_blocked += 1
            state.latencies_ms.append(elapsed_ms)
        return JSONResponse(
            status_code=429,
            content={"detail": "Rate limit exceeded", "retry_after": retry_after},
            headers={
                "X-RateLimit-Remaining": "0",
                "Retry-After": str(retry_after),
            },
        )

    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    with state.lock:
        state.total_allowed += 1
        state.latencies_ms.append(elapsed_ms)

    response.headers["X-RateLimit-Remaining"] = str(remaining)
    return response


@app.get("/")
async def serve_dashboard():
    return FileResponse("static/index.html")


@app.get("/api/resource")
async def protected_endpoint():
    return {"status": "ok", "message": "Request processed successfully"}


@app.post("/config")
async def configure_limiter(cfg: ConfigUpdate):
    state.update_config(cfg.algorithm, cfg.limit, cfg.window_or_rate)
    return {"status": "updated", "config": cfg.model_dump()}


@app.get("/metrics")
async def get_metrics():
    with state.lock:
        lats = sorted(state.latencies_ms)
        p95 = lats[int(len(lats) * 0.95)] if lats else 0.0
        return {
            "algorithm": state.algorithm_name,
            "allowed": state.total_allowed,
            "blocked": state.total_blocked,
            "p95_latency_ms": round(p95, 2),
        }