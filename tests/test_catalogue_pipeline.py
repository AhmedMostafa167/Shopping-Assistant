import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipelines"))
sys.path.insert(0, str(ROOT / "scripts"))
from build_catalogue import keep_valid  # noqa: E402
from load_catalogue import check_embeddings_match  # noqa: E402

HEADER = "parent_asin,title,description,filename,store,average_rating,rating_number,price,image\n"


def test_rows_the_application_would_reject_are_dropped(tmp_path):
    csv = tmp_path / "selected.csv"
    csv.write_text(
        HEADER
        + 'A1,Phone case,A sturdy case,meta_Electronics,Acme,4.5,10.0,9.99,http://img/1\n'
        + 'A2,No store,Has a description,meta_Electronics,,4.0,3.0,5.0,http://img/2\n'  # store missing
        + 'A3,No description,,meta_Electronics,Acme,4.0,3.0,,http://img/3\n'  # description missing
        + 'A4,No price,Kept since a missing price reads as NaN which is a float,meta_Electronics,Acme,3.0,1.0,,http://img/4\n'
        + 'A5,No image,An empty text cell reads as NaN too,meta_Electronics,Acme,3.0,1.0,2.0,\n'  # image missing
    )

    kept = keep_valid(csv)

    # Pandas reads an empty cell as NaN, a float; the Product model accepts it for price but not
    # for a text field, which is why the original catalogue lost 13 rows (12 without a store).
    assert list(kept["parent_asin"]) == ["A1", "A4"]


SETTINGS = SimpleNamespace(EMBEDDING_MODEL="embed-english-v3.0", EMBEDDING_MODEL_SIZE=1024)


def test_embeddings_from_the_configured_model_are_accepted():
    check_embeddings_match(SETTINGS, {b"embedding_model": b"embed-english-v3.0", b"embedding_size": b"1024"})


@pytest.mark.parametrize("model, size", [(b"embed-multilingual-v3.0", b"1024"), (b"embed-english-v3.0", b"384"), (b"", b"0")])
def test_embeddings_from_another_model_are_refused(model, size):
    with pytest.raises(SystemExit, match="different vector space"):
        check_embeddings_match(SETTINGS, {b"embedding_model": model, b"embedding_size": size})
