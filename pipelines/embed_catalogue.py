"""Embed every catalogue product with the application's Cohere client.

Uses the same text the application embeds ("title\\ndescription") and the same client, with its
batching, rate limiting and retries. The model name and size are stored in the Parquet file's
metadata, so the loader can refuse vectors made by a different model: a rebuilt index queried with
another encoder returns nothing useful and raises no error. Output: data/embeddings/<category>.parquet.

Needs COHERE_API_KEY in .env. Costs about $0.25 for the full catalogue.
Usage: dvc repro embed   (or: PYTHONPATH=src uv run --group dev python pipelines/embed_catalogue.py)
"""
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from controllers.EmbeddingsController import EmbeddingsController
from helpers.config import get_settings
from stores.llm.LLMEnums import DocumentTypeEnum
from stores.llm.LLMProviderFactory import LLMProviderFactory

PARAMS = yaml.safe_load(Path("params.yaml").read_text())
CATEGORY = PARAMS["catalogue"]["category"]
MODEL, SIZE = PARAMS["embeddings"]["model"], PARAMS["embeddings"]["size"]
CATALOGUE = Path("data/catalogue") / f"{CATEGORY}.csv"
OUT = Path("data/embeddings") / f"{CATEGORY}.parquet"


def main() -> None:
    catalogue = pd.read_csv(CATALOGUE)  # read as the application reads it
    texts = [EmbeddingsController.build_embedding_text(product)
             for product in catalogue.itertuples(index=False)]

    client = LLMProviderFactory(get_settings()).create("COHERE")
    client.set_embedding_model(model_id=MODEL, embedding_size=SIZE)
    vectors = client.embed_texts(texts, DocumentTypeEnum.DOCUMENT.value)
    if vectors is None or len(vectors) != len(texts):
        raise SystemExit(f"Expected {len(texts)} vectors, got {0 if vectors is None else len(vectors)}")

    table = pa.table({
        "parent_asin": pa.array(catalogue["parent_asin"].astype(str)),
        "embedding": pa.array(vectors, type=pa.list_(pa.float32(), SIZE)),
    }).replace_schema_metadata({
        "embedding_model": MODEL, "embedding_size": str(SIZE),
        "embedding_text": "title\\ndescription", "document_type": DocumentTypeEnum.DOCUMENT.value,
    })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, OUT)
    print(f"{len(vectors)} products embedded with {MODEL} ({SIZE} dimensions), written to {OUT}")


if __name__ == "__main__":
    main()
