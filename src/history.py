"""Edit-history facade over the vendored et-has version store.

Keeps app.py decoupled from et-has internals. All history for a working
folder lives in a portable ``.sean/`` directory *inside* that folder, so
sharing the folder shares the full edit history — no server required.

Each save commits a single page (one XML file), keyed by its path relative
to the working-folder root. That keeps per-page history clean and the store
portable: move the folder to another machine and the history travels with it.
"""
from __future__ import annotations

import contextlib
import logging
from pathlib import Path
from typing import Optional

from src.ET_has import InitET, Blobber, Commiter, Differ

log = logging.getLogger(__name__)

STORE_NAME = ".sean"


def _commiter(work_root: Path) -> Commiter:
    """Build a Commiter rooted at work_root's .sean store (creates it if absent)."""
    init = InitET(dir=str(work_root), store_name=STORE_NAME)
    return Commiter(init, Blobber(init))


def _rel_key(rel_path: str) -> str:
    """Normalise a working-folder-relative path to a portable forward-slash key."""
    return Path(rel_path).as_posix()


def commit_page(
    work_root: str | Path,
    rel_path: str,
    author: str = "seanc-has",
    message: str = "autosave",
    metadata: Optional[dict] = None,
) -> Optional[dict]:
    """Snapshot ``rel_path`` (relative to work_root) into ``.sean/``.

    Returns the commit dict, or None if content was unchanged / file missing.

    ``metadata`` is reserved for the model-metadata integration (prompt #3);
    it is accepted now so the save seam is stable, but not yet persisted.
    """
    work_root = Path(work_root)
    key = _rel_key(rel_path)
    commiter = _commiter(work_root)
    if metadata is not None:
        # Seam for prompt #3 — not persisted into the commit log yet.
        log.debug("model_metadata received for %s (not yet persisted): %s", key, metadata)
    # make_commit reads the tracked file relative to cwd and uses its string as
    # the commit key — chdir keeps both the read and the key folder-relative.
    with contextlib.chdir(work_root):
        return commiter.make_commit([Path(key)], author=author, message=message)


def tracked_pages(work_root: str | Path) -> list[str]:
    """Return every file key that appears in at least one commit (posix paths).

    Used to tell, at folder-open time, which pages already have edit history —
    those load faithfully (their saved state), while untracked pages are fresh
    imports that still get the layout engine run on them.
    """
    work_root = Path(work_root)
    commiter = _commiter(work_root)
    keys: set[str] = set()
    for c in commiter.load_jsonl_commits():
        keys.update(c.get("files", {}).keys())
    return sorted(keys)


def page_history(work_root: str | Path, rel_path: str) -> list[dict]:
    """Return commits that touched ``rel_path``, newest-first.

    Each entry: {commit_id, timestamp, author, message}. Excludes the blob
    hashes — callers that need content use :func:`read_version`.
    """
    work_root = Path(work_root)
    key = _rel_key(rel_path)
    commiter = _commiter(work_root)
    out = []
    for c in commiter.get_history():  # already newest-first
        if key in c.get("files", {}):
            out.append({
                "commit_id": c["commit_id"],
                "timestamp": c.get("timestamp"),
                "author": c.get("author"),
                "message": c.get("message"),
            })
    return out


def read_version(work_root: str | Path, rel_path: str, commit_id: str) -> Optional[str]:
    """Return the text of ``rel_path`` as it was at ``commit_id`` (no disk write)."""
    work_root = Path(work_root)
    key = _rel_key(rel_path)
    commiter = _commiter(work_root)
    commit = next((c for c in commiter.load_jsonl_commits() if c["commit_id"] == commit_id), None)
    if not commit:
        return None
    blob_hash = commit.get("files", {}).get(key)
    if not blob_hash:
        return None
    content = commiter.blobber.load_blob(blob_hash)
    if content is None:
        return None
    return content.decode("utf-8", errors="replace")


def page_diff(
    work_root: str | Path,
    rel_path: str,
    from_commit_id: Optional[str] = None,
    to_commit_id: Optional[str] = None,
) -> Optional[str]:
    """Unified diff for ``rel_path`` between two commits.

    Defaults to the two most-recent commits that actually touched this page
    (et-has's own default compares global HEAD~1 vs HEAD, which may be a
    different file when pages are saved one at a time).
    """
    work_root = Path(work_root)
    key = _rel_key(rel_path)
    commiter = _commiter(work_root)
    if from_commit_id is None or to_commit_id is None:
        hist = page_history(work_root, rel_path)
        if len(hist) < 2:
            return None
        to_commit_id = to_commit_id or hist[0]["commit_id"]
        from_commit_id = from_commit_id or hist[1]["commit_id"]
    return Differ(commiter).diff(key, from_commit_id=from_commit_id, to_commit_id=to_commit_id)


def restore_page(work_root: str | Path, rel_path: str, commit_id: str) -> bool:
    """Overwrite the working file with its content at ``commit_id``."""
    work_root = Path(work_root)
    key = _rel_key(rel_path)
    commiter = _commiter(work_root)
    return commiter.restore_file(key, commit_id, work_root / Path(rel_path))
