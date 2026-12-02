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
    if operations:
        api.create_commit(REPO, repo_type="dataset", operations=operations,
                          commit_message="Add DVC pipeline outputs: " + ", ".join(Path(p).name for p, _ in locked_outputs()))
    print("done")


if __name__ == "__main__":
    main()
