# Changelog

Notable changes, newest first, grouped by working session. Changes that were measured are
described with their numbers in the [improvement log](eval/IMPROVEMENT_LOG.md).

## 2026-11-29: Course review fixes

- The stack builds and starts from a clean clone with a three-command quick start. Migrations read
  the database address from the environment, one `.env` serves the application and Docker Compose,
  and `.env.example` starts the application as written.
- Two startup races on a fresh database are fixed: the pgvector extension and LangGraph's
  checkpointer tables are now created once, before the Uvicorn workers start.
- `/health` and `/health/ready`, a Docker healthcheck, and Nginx waits for a ready API.
- Chat replies name the generation model and the prompt version that produced them.
- CI builds the API image, starts it on an empty database and checks it; on `main` it pushes the
  tested image to the GitHub container registry, tagged with the commit.

## 2026-10-24: Peer review fixes

- Keyword search filters by category, and the query embedding no longer blocks the event loop.

## 2026-10-16: Publication and demo

- The README is shortened, with details in `docs/` pages; demo video, GIF and Langfuse screenshots
  from the recorded demo.
- The API image no longer contains notebooks, data or env files.
- The Grafana error-rate panel shows 0% instead of "No data" when there are no errors.

## 2026-10-14: Guardrails, storefront demo, prompt v3, monitoring

- Input limits and a memory-write guardrail, each decision traced in Langfuse, tested with hostile
  evaluation tasks (improvement log entry 7).
- Gradio storefront demo with product cards and a memories endpoint.
- Price and rating limits applied inside search; the separate filter tool is removed; prompt v3
  promoted (entry 8).
- Monitoring end to end: provisioned Grafana dashboard, metrics aggregated across workers, routes
  labelled by template.

## 2026-10-11 to 2026-10-12: Evaluation, tracing and prompt management

- The whole catalogue embedded resumably, with an HNSW vector index (entries 1 and 2).
- Stage-by-stage retrieval evaluation and a code-graded agent behaviour evaluation (entries 3 to 5).
- Langfuse tracing, user feedback and prompt management; prompt v2 promoted (entry 6).
- A recommendation score in the search tool's output.

## 2026-10-05: Groq generation and a first evaluation

- Chat generation on Groq; a first retrieval evaluation with an LLM judge, logged to MLflow.

## 2026-09-15 to 2026-09-27: Conversations, Docker and CI

- Several conversations per customer, profile and memory tables, structured logging.
- Docker Compose stack with Prometheus, Grafana and exporters, and a Dockerfile for the API.
- Cohere reranking, embedding batching and rate limiting, a test suite and CI (lint and tests).

## 2026-08-12 to 2026-08-14: Agent and hybrid retrieval

- LangGraph agent with tools, long-term memory and a PostgreSQL checkpointer.
- Hybrid retrieval with Reciprocal Rank Fusion.

## 2026-07-01 to 2026-08-03: Foundations

- FastAPI service on PostgreSQL with pgvector, using SQLAlchemy and Alembic.
- Catalogue ingestion: upload, validate, preprocess, store and embed.
- Provider factories for the language model and the vector database.
