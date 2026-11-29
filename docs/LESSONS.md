# Lessons

One line per bug fixed or surprise found, newest first:
`date · area · what broke → root cause → how to spot it next time`

- 2026-11-29 · database · On a fresh database, 3 of 4 Uvicorn workers crashed at startup → every worker ran `CREATE EXTENSION IF NOT EXISTS vector` at the same moment, and `IF NOT EXISTS` is not safe when two sessions run it concurrently → do one-time setup in a migration, which runs once before the workers start; test startup against an empty database.
- 2026-11-29 · docker, config · The README quick start failed on a clean clone: the Dockerfile copied a gitignored `alembic.ini`, `.env.example` had no `EMBEDDING_MODEL`, and `LLM_BACKEND="CoHere"` never matched `"COHERE"` → local gitignored files and a hand-edited `.env` hid all three → build and start the app from a fresh clone, in CI, not only from your working copy.
- 2026-11-29 · git · The course review graded a GitHub version without the fixes from 2026-10-16 → the push had failed (no GitHub credentials in WSL) and nobody checked afterwards → after pushing, confirm `git status` says "up to date with 'origin/…'" or that `git log origin/main..HEAD` is empty.
- 2026-10-16 · agent · Asked for a case "rated at least 4 stars", the agent said nothing matched although the search returned three valid products → the tool output shows only the review-adjusted recommendation score, never the star rating the filter used → give the model the same fields its filters use.
- 2026-10-16 · monitoring · Grafana's error-rate panel showed "No data" instead of 0% → with no 5xx responses at all, Prometheus has no 5xx series, so the division returns nothing → wrap series that may not exist yet with `or vector(0)`.
- 2026-10-16 · docker · The API image contained 335 MB of notebook data and a `.env` with a token → the `.dockerignore` sat in `docker/`, but the build context is the repository root, where Docker looks for it → keep `.dockerignore` at the root of the build context and inspect the image: `docker run --rm --entrypoint ls <image> /app`.
- 2026-10-16 · langfuse · Reading a trace through the SDK returned HTTP 410 → organisations created after 2026-09-16 cannot use Langfuse's legacy read API → read traces with `GET /api/public/v2/observations` and a `fields` parameter.
- 2026-10-15 · restore · Restoring a backup silently reverted tracked files to older versions → the backup held tracked files as well as gitignored ones → back up only what `git status --ignored` lists, and run `git status` straight after restoring.
