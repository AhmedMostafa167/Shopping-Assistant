"""Export every MLflow run to a CSV that can be committed and reviewed.

The local MLflow store (mlflow.db) is a binary SQLite file tied to the MLflow version, so it is
not committed. This writes its runs as text instead: experiment, run name, status, start time,
the git commit and data version that produced each run, and all parameters and metrics.

Usage: uv run --group dev python scripts/export_mlflow_runs.py [--output eval/results/mlflow_runs.csv]
"""
import argparse
import os

import mlflow

# Tags worth keeping; MLflow's own bookkeeping tags (mlflow.*) are left out.
KEPT_TAGS = ("git_commit", "data_version", "description", "compared_to", "framework", "langfuse_experiment")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", default="eval/results/mlflow_runs.csv")
    args = parser.parse_args()

    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db"))
    names = {e.experiment_id: e.name for e in mlflow.search_experiments()}
    runs = mlflow.search_runs(search_all_experiments=True, order_by=["start_time ASC"])

    runs.insert(0, "experiment", runs["experiment_id"].map(names))
    runs = runs.rename(columns={"tags.mlflow.runName": "run_name"})
    tag_columns = [f"tags.{tag}" for tag in KEPT_TAGS if f"tags.{tag}" in runs.columns]
    data_columns = sorted(c for c in runs.columns if c.startswith(("params.", "metrics.")))
    columns = ["experiment", "run_name", "status", "start_time", "run_id", *tag_columns, *data_columns]
    runs[columns].to_csv(args.output, index=False)
    print(f"{len(runs)} runs from {runs['experiment'].nunique()} experiments written to {args.output}")


if __name__ == "__main__":
    main()
