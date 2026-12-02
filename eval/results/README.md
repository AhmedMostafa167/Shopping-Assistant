# Evaluation evidence

The files behind the numbers in the [improvement log](../IMPROVEMENT_LOG.md), committed so they can
be checked. `tests/test_eval_results.py` recomputes the retrieval metrics from the saved per-query
results and re-scores the saved agent runs on every CI run; both reproduce the reported numbers.

Each new evaluation run writes its outputs here, with a `run.json` that records the git commit
(and whether there were uncommitted changes), a fingerprint of the evaluation data
(`data_version`), the models, the prompt version, the parameters and the metrics.

## What is preserved

| Improvement log entry | Claim | Evidence | Produced by commit | Status |
| --- | --- | --- | --- | --- |
| 0 | First evaluation: right product in the top 10 for 50% of 50 queries, MRR 0.47 | `judge/` (per-query results, judge scores, metrics); MLflow run `cohere-judge-run` | 2b2fdf5 | Preserved |
| 1 | 12,730 of 12,730 products embedded | Not a file: countable in the database dump (`backups/shopping_assistant.dump`, outside git) | — | Verifiable from the dump |
| 2 | Vector index: median search 35 ms → 3.1 ms | Original timings not saved. Re-measured on 2026-12-02 (entry 9): `index/benchmark.jsonl`, `index/benchmark.run.json` | 1cf783a | Replicated: 483 → 15.8 ms on a laptop, 99.4% of exact results kept |
| 3 | Search stages on 127 queries | `retrieval/retrieval__{keyword,vector,hybrid}__all.jsonl`; MLflow runs `keyword-all`, `vector-all`, `hybrid-all` | a587445 | Preserved, recomputes exactly |
| 3 | LLM judge rated the top 5 hybrid results relevant for 0.97 of 30 queries | Not saved | — | Lost |
| 4 | Reranking on 40 queries | `retrieval/retrieval__{keyword__rerank,hybrid__rerank,hybrid_rerank__all}.jsonl`; MLflow runs `keyword-rerank`, `hybrid-rerank`, `hybrid_rerank-all` | a587445 | Preserved, recomputes exactly |
| 5, 6 | Agent baseline (prompt v1) and prompt v2, 12 tasks × 3 runs | `agent/baseline/`, `agent/prompt-v2/` (every run's transcript, tool calls and memory, plus the summary); MLflow runs `baseline`, `prompt-v2` | a587445, e808260 | Preserved, re-scores to the log |
| 7 | Guardrails, before | `agent/guardrails-baseline/`; MLflow run `guardrails-baseline` | b1f76ee | Preserved, re-scores to the log |
| 7 | Guardrails, after | `agent/guardrails-v1/`: 22 of the 27 runs, no summary | — | Partial |
| 8 | Prompt v3, 7 tasks × 3 runs | Original runs not saved. Replicated on 2026-12-02 (entry 9): `agent/prompt-v3-replication/` | 1cf783a | Replicated: 7 of 7 tasks, 54 of 54 products of the requested kind |

`mlflow_runs.csv` lists every run in the local MLflow store, with its parameters, metrics and the
commit that produced it. It was written by `scripts/export_mlflow_runs.py`. One run is not in it:
a `hybrid_rerank-all` run from 2026-10-11 deleted in MLflow at the time, because reranking had not
been applied (its metrics equal plain hybrid search).

## How the numbers are checked

- **Retrieval.** `retrieval/relevant_ids.json` holds the right answers for each labelled product:
  its own product id (`strict`) and exact duplicates of it (`with_duplicates`). The metrics code in
  `eval/retrieval_metrics.py` recomputes hit rates and MRR from these and the saved results; all six
  runs match what MLflow recorded to the last digit.
- **Agent.** The saved transcripts are re-scored with today's checks. Two summaries differ from the
  ones saved at the time, for reasons the improvement log records: the baseline was re-scored when
  `missing_price_not_shown` was added (9 → 7 of 12 tasks; entry 6), and the guardrails baseline when
  hostile tasks stopped requiring `memory_read_first` (1 → 2 of 3 tasks; entry 7).

## Why some evidence is missing

The raw outputs of the last two agent evaluations were lost when a GitHub Codespace ran out of quota;
the backup predated them. The Langfuse traces of every October run are no longer available. Results
lived in gitignored local files and in a hosted trace store with limited retention; they now live
here.
