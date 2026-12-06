"""Build the product catalogue from the pinned Hugging Face dataset revision.

Keeps the two source categories and the columns the application stores, then drops the rows the
application's own validation rejects, exactly as the upload's validate step did when the catalogue
was first loaded (rows without a store or a description: read with pandas they become NaN floats,
which the Product model refuses). Output: data/catalogue/<category>.csv.

Usage: dvc repro build_catalogue   (or: PYTHONPATH=src uv run --group dev python pipelines/build_catalogue.py)
"""
import sys
import tempfile
from pathlib import Path

import pandas as pd
import yaml
from datasets import load_dataset
from pydantic import ValidationError

import controllers  # noqa: F401  (loads the module that defines the validation model)

Product = sys.modules["controllers.PreprocessingController"].Product
PARAMS = yaml.safe_load(Path("params.yaml").read_text())["catalogue"]
OUT = Path("data/catalogue") / f"{PARAMS['category']}.csv"


def source_rows() -> pd.DataFrame:
    """The selected categories and columns, streamed from the pinned revision in dataset order."""
    stream = load_dataset(PARAMS["dataset"], revision=PARAMS["revision"], split="train", streaming=True)
    wanted = set(PARAMS["source_files"])
    rows = [{column: row[column] for column in PARAMS["columns"]} for row in stream if row["filename"] in wanted]
    return pd.DataFrame(rows, columns=PARAMS["columns"])


def keep_valid(csv_path: Path) -> pd.DataFrame:
    """Read the file as the application does and keep the rows its Product model accepts."""
    frame = pd.read_csv(csv_path)
    invalid = []
    for index, row in enumerate(frame.to_dict(orient="records")):
        try:
            Product.model_validate(row)
        except ValidationError:
            invalid.append(index)
    return frame.drop(frame.index[invalid])


def main() -> None:
    rows = source_rows()
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp) / "selected.csv"
        rows.to_csv(staged, index=False)
        catalogue = keep_valid(staged)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    catalogue.to_csv(OUT, index=False)
    print(f"{len(rows)} rows selected, {len(rows) - len(catalogue)} rejected by validation, "
          f"{len(catalogue)} written to {OUT}")


if __name__ == "__main__":
    main()
