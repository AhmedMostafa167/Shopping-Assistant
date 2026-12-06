"""Upload the DVC pipeline's outputs to the public Hugging Face dataset repository.

The DVC remote is that repository read over HTTPS, so anyone can `dvc pull` with no account; DVC
cannot upload to it, so this script does what `dvc push` would: it uploads every object dvc.lock
records from the local DVC cache, at the path DVC reads it from (files/md5/<2 chars>/<rest>).

Needs a Hugging Face token with write access (`huggingface-cli login`).
Usage: uv run --group dev python scripts/push_data.py
"""
from pathlib import Path

import yaml
from huggingface_hub import CommitOperationAdd, HfApi

REPO = "Ahmed167/amazon-products-agentic-rag"
CACHE = Path(".dvc/cache/files/md5")
# The dataset card, versioned with the code and published as the repository's README.
CARD = Path("docs/hf_dataset_card.md")


def locked_outputs() -> list[tuple[str, str]]:
    """(path, md5) of every output recorded in dvc.lock."""
    stages = yaml.safe_load(Path("dvc.lock").read_text())["stages"]
    return [(out["path"], out["md5"]) for stage in stages.values() for out in stage.get("outs", [])]


def main() -> None:
    api = HfApi()
    present = set(api.list_repo_files(REPO, repo_type="dataset"))
    operations = []
    for path, md5 in locked_outputs():
        remote_path = f"files/md5/{md5[:2]}/{md5[2:]}"
        if remote_path in present:
            print(f"already uploaded: {path} ({md5})")
            continue
        cached = CACHE / md5[:2] / md5[2:]
        if not cached.exists():
            raise SystemExit(f"{path} ({md5}) is not in the local DVC cache; run `dvc repro` first.")
        operations.append(CommitOperationAdd(path_in_repo=remote_path, path_or_fileobj=str(cached)))
        print(f"uploading: {path} ({md5}, {cached.stat().st_size / 1e6:.1f} MB)")
    card_text = CARD.read_text()
    published = api.hf_hub_download(REPO, "README.md", repo_type="dataset") if "README.md" in present else None
    if published is None or Path(published).read_text() != card_text:
        operations.append(CommitOperationAdd(path_in_repo="README.md", path_or_fileobj=card_text.encode()))
        print("uploading: the dataset card (README.md)")
    if operations:
        api.create_commit(REPO, repo_type="dataset", operations=operations,
                          commit_message="Update the DVC pipeline outputs and the dataset card")
    print("done")


if __name__ == "__main__":
    main()
