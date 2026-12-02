"""What produced an evaluation result, saved next to the result.

A result can only be checked or reproduced if the code, the data and the settings behind it are
known. Each run records them in a run.json beside its outputs, which are committed.
"""
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def _git(*args: str) -> str:
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL).decode().strip()


def git_state() -> dict:
    """The commit the run used, and whether uncommitted changes could have affected it."""
    try:
        return {"git_commit": _git("rev-parse", "HEAD"), "git_dirty": bool(_git("status", "--porcelain"))}
    except Exception:
        return {"git_commit": "unknown", "git_dirty": None}


def data_version(path: Path) -> str:
    """A fingerprint of a data file's content: it changes whenever the file changes."""
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def dvc_outputs(lock_file: Path = Path("dvc.lock")) -> dict:
    """The catalogue and embeddings versions (DVC hashes) the database was loaded from.

    With these, `dvc checkout` at the run's commit gives back the exact data it used.
    """
    if not Path(lock_file).exists():
        return {}
    import yaml  # only needed when the repository has a DVC pipeline

    stages = yaml.safe_load(Path(lock_file).read_text()).get("stages", {})
    return {out["path"]: out["md5"] for stage in stages.values() for out in stage.get("outs", [])}


def write_run_record(path: Path, **fields) -> None:
    record = {
        "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **git_state(),
        "data_files": dvc_outputs(),
        **fields,
    }
    Path(path).write_text(json.dumps(record, indent=2, sort_keys=True, default=str) + "\n")
