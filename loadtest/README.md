# Load test of the chat API

How many shoppers the service handles at once before it slows down, measured with Locust against
the Docker Compose stack (four Uvicorn workers behind Nginx, PostgreSQL with pgvector and the full
12,730-product catalogue).

## Method

**The model providers are faked.** Against Groq's free tier a load test measures its rate limit,
not this service. `FakeProvider` (`src/stores/llm/providers/FakeProvider.py`) replaces Groq and
Cohere behind the same interface, and keeps everything else real: the agent loop and its tools,
the LangGraph checkpointer, memory writes, keyword and vector search over the catalogue. Each fake
call waits as long as the real provider took in our measurements (a model call 0.8 s, an embedding
0.19 s, a rerank 0.21 s), because a request waiting on a provider still holds a connection and a
worker. It refuses to start unless `ALLOW_FAKE_PROVIDER=true`.

**Realistic traffic.** Each simulated shopper opens a conversation and, with a pause of 5 to 15 s
between actions (a person reading a reply), mostly asks for products, sometimes states a preference,
makes small talk, looks at what the assistant remembers, or starts a new conversation
(`locustfile.py`). Requests go through Nginx.

**Levels.** 5, 10, 25, 50, 100 and 200 shoppers, 4 minutes each, on one laptop (4 cores, about
5 GB of memory under WSL), with container CPU, memory and database connections sampled every 5 s
during each run.

## Results (2026-12-02)

One user, warm: a product request takes about 2.8 s, which is the simulated provider time (three
model calls, an embedding and a rerank); the service itself adds 0.1 to 0.2 s.

| Shoppers | Chat requests | Failures | Chat p50 | Chat p95 | Chat p99 | Chat requests/s | Memories read p95 | API CPU avg / max | Database CPU avg / max | Database connections (max) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 77 | 0 | 2.2 s | 3.7 s | 5.4 s | 0.36 | 41 ms | 14% / 72% | 9% / 40% | 10 |
| 10 | 155 | 0 | 2.1 s | 3.0 s | 3.0 s | 0.72 | 51 ms | 14% / 51% | 7% / 27% | 10 |
| 25 | 381 | 0 | 2.2 s | 3.1 s | 3.4 s | 1.74 | 52 ms | 33% / 124% | 13% / 38% | 14 |
| **50** | **778** | **0** | **2.2 s** | **3.2 s** | **3.9 s** | **3.56** | **80 ms** | 60% / 120% | 22% / 68% | 21 |
| 100 | 1,257 | 0 | 2.4 s | 28 s | 37 s | 5.76 | 3.7 s | 146% / 325% | 46% / 125% | 35 |
| 200 | 1,524 | 0 | 13 s | 34 s | 41 s | 6.97 | 3.6 s | 210% / 311% | 75% / 183% | 64 |

CPU is per container, out of 400% for four cores. API memory stayed at about 950 MB at every level.
Reports: `reports/2026-12-02/` (Locust CSVs and logs for every level, HTML for 50 and 100 shoppers,
`u<N>_resources.csv` for the sampled resources).

## What it shows

- **Up to 50 shoppers the service does not slow down.** Throughput grows in step with the number of
  shoppers while p95 stays at the single-user level (3.2 s against 2.8 s for one product request).
  The target, p95 under 5 s at 50 shoppers with no errors, is met.
- **The saturation point is between 50 and 100 shoppers.** Doubling to 100 raised throughput only
  1.6 times and p95 from 3.2 s to 28 s, while the median barely moved: a growing share of requests
  queues. At 200, throughput is almost flat and the median is 13 s.
- **The bottleneck is CPU.** At 100 shoppers the API reached 325% and the database 125% of the same
  four cores, while memory did not change. Even the memories read, a single database query, went
  from 80 ms to 3.7 s at p95: requests were waiting for a worker, not for the database.
- **The next limit would be database connections.** At 200 shoppers the stack held 64 connections:
  four workers × (SQLAlchemy's pool of 5 plus 10 overflow, and one checkpointer connection). Beyond
  that, requests would wait for a connection.
- **Four workers do not mean four requests at a time.** Each worker is asynchronous: while one
  request waits on a provider, it serves others. A chat turn is mostly waiting, so a worker holds
  many requests at once, and the limit is CPU work, not the number of workers.

**Predictions recorded before the run:** p95 at 50 shoppers would be very high; saturation would
start around 5 shoppers; the first bottleneck would be memory. The measurements disagree on all three,
for the reason in the last point above.

## With the real provider

The service is not the limit in practice. Groq's free tier allows 8,000 tokens a minute, and one
product request uses about 5,000 to 11,000 tokens (measured in October), so the real ceiling is about
one product request per minute, around 200 times less than the 3.56 requests a second this stack
handles at 50 shoppers. Serving real shoppers needs a paid provider tier first; then this test says
how far one machine goes.

## Limits of this test

- The load generator, the API and the database share one laptop's four cores, so absolute numbers
  are low; on a server the saturation point moves, and the method stays the same.
- The fake answers instantly apart from its fixed delays: it does not model longer generation for
  longer conversations, or provider latency spikes.
- One run per level.

**Next, one change at a time:** profile the API's CPU at 100 shoppers (for example with py-spy) to
see which Python work dominates, then re-measure; a larger database pool only matters once CPU is no
longer the limit.

## How to run it

```bash
# 1. Start the stack with the fake provider and no tracing (the catalogue must be loaded)
docker compose --env-file .env -f docker/docker-compose.yml -f loadtest/docker-compose.loadtest.yml up -d --build fastapi nginx

# 2. Run the levels (default 5 10 25 50; 4 minutes each), results in loadtest/reports/<date>/
loadtest/run_levels.sh 5 10 25 50 100 200

# 3. Go back to the real providers afterwards
docker compose --env-file .env -f docker/docker-compose.yml up -d fastapi nginx
```

The simulated shoppers are stored as profiles named `load-…`; delete them afterwards if the
database is also used for a demo.
