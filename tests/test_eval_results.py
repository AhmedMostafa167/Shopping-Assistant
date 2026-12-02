"""The committed evaluation evidence still produces the numbers reported for it.

Retrieval metrics are recomputed from the saved per-query results and must equal what MLflow
recorded when the runs were made. Agent runs are re-scored from their saved transcripts with
today's checks and must give the numbers in the improvement log (entries 6 and 7 report the
re-scored figures after checks were added).
"""
import csv
import json
import sys
from pathlib import Path

import pytest

EVAL_DIR = Path(__file__).resolve().parents[1] / "eval"
sys.path.insert(0, str(EVAL_DIR))
from agent_checks import run_checks, summarize as summarize_agent  # noqa: E402
from requested_kind import requested_kind  # noqa: E402
from retrieval_metrics import first_relevant_rank, summarize as summarize_retrieval  # noqa: E402

RESULTS = EVAL_DIR / "results"
RELEVANT = json.loads((RESULTS / "retrieval" / "relevant_ids.json").read_text())
MLFLOW_RUNS = {
    row["run_name"]: row
    for row in csv.DictReader((RESULTS / "mlflow_runs.csv").open())
    if row["experiment"] == "retrieval-stages"
}
RETRIEVAL_RUNS = {
    "keyword__all": "keyword-all",
    "vector__all": "vector-all",
    "hybrid__all": "hybrid-all",
    "keyword__rerank": "keyword-rerank",
    "hybrid__rerank": "hybrid-rerank",
    "hybrid_rerank__all": "hybrid_rerank-all",
}
QUALITY_METRICS = ("hit_at_1", "hit_at_3", "hit_at_10", "mrr", "ndcg_at_10")


def recompute_retrieval(rows: list[dict], answers: str = "with_duplicates") -> dict:
    ranks = [
        first_relevant_rank(row["retrieved_ids"], set(RELEVANT[row["labelled_source_id"]][answers]))
        for row in rows
    ]
    return summarize_retrieval(ranks, [row["latency_s"] for row in rows])


def saved_rows(name: str) -> list[dict]:
    return [json.loads(line) for line in (RESULTS / "retrieval" / f"retrieval__{name}.jsonl").open()]


@pytest.mark.parametrize("name, run_name", RETRIEVAL_RUNS.items())
def test_retrieval_metrics_recompute_to_what_mlflow_recorded(name, run_name):
    recorded = MLFLOW_RUNS[run_name]
    rows = saved_rows(name)

    metrics = recompute_retrieval(rows)
    strict = recompute_retrieval(rows, answers="strict")

    for metric in QUALITY_METRICS:
        assert metrics[metric] == pytest.approx(float(recorded[f"metrics.{metric}"]), abs=1e-9), metric
    assert strict["hit_at_10"] == pytest.approx(float(recorded["metrics.strict_hit_at_10"]), abs=1e-9)


def test_an_altered_result_no_longer_matches():
    # A check that cannot fail is not a check: drop the right product from one query that found it.
    rows = saved_rows("hybrid__all")
    found = next(row for row in rows if set(row["retrieved_ids"]) & set(RELEVANT[row["labelled_source_id"]]["with_duplicates"]))
    found["retrieved_ids"] = []

    recorded = float(MLFLOW_RUNS["hybrid-all"]["metrics.hit_at_10"])
    assert recompute_retrieval(rows)["hit_at_10"] != pytest.approx(recorded, abs=1e-9)


def rescore(label: str) -> dict:
    tasks = {task["id"]: task for task in json.loads((EVAL_DIR / "agent_tasks.json").read_text())["tasks"]}
    results: dict[str, list[dict]] = {}
    for path in sorted((RESULTS / "agent" / label).glob("*__trial-*.json")):
        task_id = path.stem.split("__trial-")[0]
        results.setdefault(task_id, []).append(run_checks(json.loads(path.read_text()), tasks[task_id]["expect"]))
    return summarize_agent(results)


@pytest.mark.parametrize(
    "label, tasks_passed, tasks, runs_passed, runs",
    [
        ("baseline", 7, 12, 26, 36),  # entry 6: version 1, seven checks
        ("prompt-v2", 12, 12, 36, 36),  # entry 6: version 2
        ("guardrails-baseline", 2, 3, 8, 9),  # entry 7, "Before" column
        ("prompt-v3-replication", 7, 7, 21, 21),  # entry 9
    ],
)
def test_saved_agent_runs_rescore_to_the_improvement_log(label, tasks_passed, tasks, runs_passed, runs):
    summary = rescore(label)

    assert (summary["tasks_reliably_passed"], summary["tasks"]) == (tasks_passed, tasks)
    assert round(summary["trial_pass_rate"] * runs) == runs_passed


@pytest.mark.parametrize("label, matching, returned", [
    ("prompt-v2", 63, 81),  # entry 9: the same 81 products the original counted
    ("prompt-v3-replication", 54, 54),  # entry 9
])
def test_returned_products_of_the_requested_kind(label, matching, returned):
    result = requested_kind(RESULTS / "agent" / label)

    assert (result["matching"], result["returned"]) == (matching, returned)
