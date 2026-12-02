"""Load the catalogue and its embeddings into an empty database, with no API calls.

Takes the outputs of the DVC pipeline (`dvc pull` downloads them; `dvc repro` rebuilds them) and
stores them through the application's own models, the same way the upload, store and embed
endpoints do, then builds the vector index. Refuses embeddings made with a different model or size
than the application is configured for, and refuses to load into a database that has products.

Usage (database migrated, settings in .env): PYTHONPATH=src uv run python scripts/load_catalogue.py
"""
import asyncio
import os
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import yaml
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from controllers.EmbeddingsController import EmbeddingsController
from helpers.config import get_settings
from models import AssetModel, CategoryModel, ProductModel
from models.db_schemes import Asset, Product
from stores.vectordb.providers import PGVectorProvider

CATEGORY = yaml.safe_load(Path("params.yaml").read_text())["catalogue"]["category"]
CATALOGUE = Path("data/catalogue") / f"{CATEGORY}.csv"
EMBEDDINGS = Path("data/embeddings") / f"{CATEGORY}.parquet"
BATCH = 500


def check_embeddings_match(settings, metadata: dict) -> None:
    """The vectors must come from the model the application will embed queries with."""
    model = metadata.get(b"embedding_model", b"").decode()
    size = int(metadata.get(b"embedding_size", b"0"))
    if (model, size) != (settings.EMBEDDING_MODEL, settings.EMBEDDING_MODEL_SIZE):
        raise SystemExit(f"The embeddings were made with {model} ({size} dimensions) but the application is "
                         f"configured for {settings.EMBEDDING_MODEL} ({settings.EMBEDDING_MODEL_SIZE}); "
                         "queries would be compared in a different vector space.")


async def load() -> None:
    settings = get_settings()
    embeddings = pq.read_table(EMBEDDINGS)
    check_embeddings_match(settings, embeddings.schema.metadata or {})
    catalogue = pd.read_csv(CATALOGUE)  # read as the application reads an uploaded file
    vectors = dict(zip(embeddings.column("parent_asin").to_pylist(), embeddings.column("embedding").to_pylist()))
    missing = set(catalogue["parent_asin"]) - set(vectors)
    if missing:
        raise SystemExit(f"{len(missing)} catalogue products have no embedding; run `dvc repro` or `dvc pull`.")

    engine = create_async_engine(settings.database_url("postgresql+asyncpg"))
    db_client = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with db_client() as session:
            existing = (await session.execute(select(func.count()).select_from(Product))).scalar_one()
        if existing:
            raise SystemExit(f"The database already has {existing} products; load into an empty database.")

        await (await CategoryModel.create_instance(db_client=db_client)).get_category_or_create_one(CATEGORY)
        asset = await (await AssetModel.create_instance(db_client=db_client)).create_asset(Asset(
            asset_type="text/csv", asset_name=CATALOGUE.name, asset_size=os.path.getsize(CATALOGUE),
            asset_category_name=CATEGORY,
        ))
        products = [
            Product(source_id=row["parent_asin"], title=row["title"], description=row["description"],
                    store=row["store"], average_rating=row["average_rating"], rating_number=row["rating_number"],
                    price=row["price"], image=row["image"], category_name=CATEGORY, asset_id=asset.asset_id)
            for row in catalogue.to_dict(orient="records")
        ]
        product_model = await ProductModel.create_instance(db_client=db_client)
        await product_model.insert_many_products(products, batch_size=BATCH)

        async with db_client() as session:
            stored = (await session.execute(select(Product).where(Product.category_name == CATEGORY))).scalars().all()
        vector_db = PGVectorProvider(db_client, default_vector_size=settings.EMBEDDING_MODEL_SIZE)
        table = EmbeddingsController(vector_db, embedding_client=None).create_table_name(CATEGORY)
        await vector_db.create_table(table, embedding_size=settings.EMBEDDING_MODEL_SIZE)
        inserted = await vector_db.insert_many(
            table_name=table,
            texts=[EmbeddingsController.build_embedding_text(product) for product in stored],
            vectors=[vectors[product.source_id] for product in stored],
            record_ids=[product.product_id for product in stored],
            batch_size=BATCH,
        )
        if not inserted:
            raise SystemExit("Inserting the embeddings failed; see the log above.")
        await vector_db.create_vector_index(table_name=table)
        print(f"Loaded {len(stored)} products and their embeddings into {table}, with its vector index.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(load())
