# Adaptive API Rate-Limiter & Traffic Surge Simulator

A high-concurrency FastAPI gateway and interactive observability dashboard implementing **Token Bucket**, **Sliding Window Log**, and **Fixed Window Counter** rate-limiting algorithms from scratch.

## Architecture

```mermaid
flowchart LR
    Client[Traffic Surge Simulator] -->|HTTP Requests| MW[FastAPI Rate-Limiter Middleware]
    MW -->|Check Quota| Algo{Active Algorithm}
    Algo -->|Token Bucket| TB[Thread-Safe In-Memory Store]
    Algo -->|Sliding Window| SW[Timestamp Deque Log]
    Algo -->|Fixed Window| FW[Window Counter]
    MW -->|200 OK + Headers| API[/api/resource]
    MW -->|429 Too Many Requests| Block[Throttled Response]
    MW -->|Latency & Counts| Dash[Live Chart.js Dashboard]
```

## Algorithm Trade-Offs

| Algorithm | Burst Handling | Boundary Spike Risk | Memory Complexity |
| :--- | :--- | :--- | :--- |
| **Token Bucket** | Allows controlled bursts up to capacity | Low | $O(1)$ per client |
| **Sliding Window Log** | Strict enforcement across rolling window | None | $O(K)$ timestamps per client |
| **Fixed Window Counter** | Resets abruptly at fixed intervals | High (2x burst at window edges) | $O(1)$ per client |

## Quick Start

```bash
git clone https://github.com/Ritha-Shree/adaptive-rate-limiter.git
cd adaptive-rate-limiter
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python -m pytest
python -m uvicorn main:app --reload
```

Open `http://127.0.0.1:8000` in your browser to run live traffic surge simulations.