"""Time vector search with and without the HNSW index, and how much of the exact top 10 the index keeps.

Re-measures improvement log entry 2, whose original timings were not saved. Runs the application's
own vector search query (PGVectorProvider.search_by_vector) for 100 query vectors, first as an exact
search with index scans disabled, then through the HNSW index. The query vectors are 100 catalogue
products' stored embeddings, chosen by a fixed rule, so the benchmark makes no embedding API calls.

Usage (database running, settings in .env): PYTHONPATH=src:eval uv run python eval/benchmark_vector_index.py
"""
import argparse
import json
import os
import platform
import statistics
import time
from pathlib import Path

import psycopg

from helpers.config import get_settings
from lineage import data_version, write_run_record

TABLE = "table_1024_electronics_cellphones"
INDEX = f"{TABLE}_vector_idx"
CATEGORY = "electronics_cellphones"
# The application's query: ordering by the distance itself is what lets PostgreSQL use the index.
SEARCH_SQL = (
    f"SELECT product_id, vector <=> %(vector)s::vector AS distance FROM {TABLE} "
    "JOIN products USING (product_id) WHERE products.category_name = %(category)s "
    "ORDER BY distance LIMIT 10"
)
DUMP = Path("backups/shopping_assistant.dump")


def search(conn, vector: str) -> tuple[list[int], float]:
    started = time.perf_counter()
    ids = [row[0] for row in conn.execute(SEARCH_SQL, {"vector": vector, "category": CATEGORY}).fetchall()]
    return ids, (time.perf_counter() - started) * 1000


def timed_block(conn, queries: list, exact: bool) -> list[tuple[list[int], float]]:
    """All queries in one mode, after a warm-up pass in that mode.

    The modes run in separate blocks: an exact search reads every vector, which evicts the
    index from PostgreSQL's memory, so alternating the two measured disk reads, not search.
    """
    conn.execute(f"SET enable_indexscan = {'off' if exact else 'on'}")
    try:
        plan = "\n".join(row[0] for row in conn.execute("EXPLAIN " + SEARCH_SQL,
                                                          {"vector": queries[0][1], "category": CATEGORY}).fetchall())
        assert (INDEX in plan) != exact, f"the {'exact' if exact else 'indexed'} block runs the wrong plan"
        for _, vector in queries:
            search(conn, vector)
        return [search(conn, vector) for _, vector in queries]
    finally:
        conn.execute("RESET enable_indexscan")


def plan_uses_index(conn, vector: str, exact: bool) -> bool:
    with conn.transaction(), conn.cursor() as cur:
        if exact:
            cur.execute("SET LOCAL enable_indexscan = off")
        cur.execute("EXPLAIN " + SEARCH_SQL, {"vector": vector, "category": CATEGORY})
        return INDEX in "\n".join(row[0] for row in cur.fetchall())


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * share))]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--queries", type=int, default=100)
    parser.add_argument("--output-dir", default="eval/results/index")
    args = parser.parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Autocommit: each search is one statement, with no transaction round trips around it.
    # No prepared statements: psycopg prepares a query after five runs, and PostgreSQL keeps
    # its plan even when enable_indexscan changes, so the exact block reused the index plan.
    with psycopg.connect(get_settings().database_url(), autocommit=True, prepare_threshold=None) as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT product_id, vector::text FROM {TABLE} ORDER BY md5(product_id::text) LIMIT %s",
                        (args.queries,))
            queries = cur.fetchall()

        # The timings mean nothing unless each mode really runs the plan it claims.
        assert plan_uses_index(conn, queries[0][1], exact=False), "the indexed search does not use the HNSW index"
        assert not plan_uses_index(conn, queries[0][1], exact=True), "the exact search still uses the index"

        index_runs = timed_block(conn, queries, exact=False)
        exact_runs = timed_block(conn, queries, exact=True)
        rows = [{"query_product_id": product_id, "exact_ms": exact_ms, "index_ms": index_ms,
                 "exact_top10": exact_ids, "index_top10": index_ids,
                 "kept_of_exact_top10": len(set(exact_ids) & set(index_ids))}
                for (product_id, _), (exact_ids, exact_ms), (index_ids, index_ms)
                in zip(queries, exact_runs, index_runs)]

    exact_ms = [row["exact_ms"] for row in rows]
    index_ms = [row["index_ms"] for row in rows]
    kept = sum(row["kept_of_exact_top10"] for row in rows)
    metrics = {
        "queries": len(rows),
        "exact_median_ms": statistics.median(exact_ms), "exact_p95_ms": percentile(exact_ms, 0.95),
        "index_median_ms": statistics.median(index_ms), "index_p95_ms": percentile(index_ms, 0.95),
        "exact_top10_kept": kept / (10 * len(rows)),
        "searches_missing_any_exact_result": sum(1 for row in rows if row["kept_of_exact_top10"] < 10),
    }
    with (out_dir / "benchmark.jsonl").open("w") as handle:
        handle.writelines(json.dumps(row) + "\n" for row in rows)
    write_run_record(out_dir / "benchmark.run.json", table=TABLE, index=INDEX, query_selection=(
        "the stored embeddings of 100 catalogue products, ordered by md5 of their id"),
        data_version=data_version(DUMP) if DUMP.exists() else "unknown", metrics=metrics,
        environment={"machine": platform.platform(), "cpu_count": os.cpu_count(),
                     "note": "timings depend on the machine and on whether the index is in memory"})
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
