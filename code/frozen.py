"""Study 009 Python write guards (frozen version fz-1), the Python side of code/guards.ts.

- frozen_head(): the git commit of the frozen code. It refuses to run when code/ or preregistration.md has uncommitted
  changes, so each output file names the exact code that made it.
- write_once(): writes data/<file> only when it does not exist, then data/<file>.meta.json with the versions, the
  commit, the run time, the row count, and the file hash (the same fields as writeMeta in guards.ts).
- read_jsonl(), read_meta(): the readers of the cohort, slice, and feature files.

No function here reads a view value or any other outcome.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone
from typing import Iterable, Iterator

FROZEN_VERSION = "fz-1"
STUDY_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def _git(*args: str) -> str:
    r = subprocess.run(["git", *args], cwd=STUDY_DIR, capture_output=True, text=True, check=False)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr}")
    return r.stdout.strip()


def frozen_head() -> str:
    dirty = _git("status", "--porcelain", "--", "code", "preregistration.md")
    if dirty:
        raise RuntimeError(f"uncommitted changes in the frozen code:\n{dirty}")
    return _git("rev-parse", "HEAD")


def data_path(name: str) -> str:
    return os.path.join(STUDY_DIR, "data", name)


class DataFileError(RuntimeError):
    """A data file is missing or unreadable. The run stops: no frozen step continues on a partial input."""


def read_jsonl(path: str) -> Iterator[dict]:
    line_no = 0
    try:
        with open(path, encoding="utf-8") as f:
            for line_no, line in enumerate(f, 1):
                if line.strip():
                    yield json.loads(line)
    except (OSError, ValueError) as e:
        raise DataFileError(f"{path}: line {line_no}: {e}") from e


def read_meta(path: str) -> dict:
    try:
        with open(f"{path}.meta.json", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise DataFileError(f"{path}.meta.json: {e}") from e


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    except OSError as e:
        raise DataFileError(f"{path}: {e}") from e
    return h.hexdigest()


def write_once_npy(name: str, array, meta: dict) -> str:
    """Write data/<name> (a .npy array) once, with the same meta file as write_once."""
    import numpy as np

    head = frozen_head()
    path = data_path(name)
    if os.path.exists(path):
        raise RuntimeError(f"{name} exists; outputs are written once")
    try:
        with open(f"{path}.partial", "wb") as f:
            np.save(f, array)
        os.replace(f"{path}.partial", path)
        body = {**meta, "frozen_version": FROZEN_VERSION, "git_head": head, "rows": int(array.shape[0]),
                "written_at": datetime.now(timezone.utc).isoformat(), "file_sha256": _sha256_file(path)}
        with open(f"{path}.meta.json", "w", encoding="utf-8") as f:
            json.dump(body, f, indent=2)
            f.write("\n")
    except OSError as e:
        raise DataFileError(f"{name}: write failed: {e}") from e
    return path


def write_once(name: str, rows: Iterable[dict] | dict, meta: dict) -> str:
    """Write data/<name> once. A .jsonl name takes rows; a .json name takes one object. Returns the path."""
    head = frozen_head()
    path = data_path(name)
    if os.path.exists(path):
        raise RuntimeError(f"{name} exists; outputs are written once")
    part = f"{path}.partial"
    n = 0
    try:
        with open(part, "w", encoding="utf-8") as f:
            if name.endswith(".jsonl"):
                for r in rows:  # type: ignore[union-attr]
                    f.write(json.dumps(r, separators=(",", ":")) + "\n")
                    n += 1
            else:
                f.write(json.dumps(rows, indent=2) + "\n")
                n = 1
        os.replace(part, path)
        body = {**meta, "frozen_version": FROZEN_VERSION, "git_head": head, "rows": n,
                "written_at": datetime.now(timezone.utc).isoformat(), "file_sha256": _sha256_file(path)}
        with open(f"{path}.meta.json", "w", encoding="utf-8") as f:
            json.dump(body, f, indent=2)
            f.write("\n")
    except OSError as e:
        raise DataFileError(f"{name}: write failed: {e}") from e
    return path
