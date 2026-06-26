# Vendored from the et-has sibling project (github: et-has, the "-has" tool family).
# Local edits vs upstream: (1) InitET accepts a `store_name` so seanc-has can use
# ".sean" instead of ".snapshot"; (2) print() calls routed through stdlib logging
# so they stay silent inside the packaged desktop app.
from pathlib import Path
import os
import logging
from typing import Optional

log = logging.getLogger(__name__)

STORE_DIR = ".snapshot"
COMMITS_LOG = "commits.jsonl"
BLOBS_DIR = "blobs"
HEAD_FILE = "HEAD"


class InitET:
    def __init__(self, dir: Optional[str] = None, store_name: str = STORE_DIR) -> None:
        self.base_dir: Path = Path(dir) if dir else Path(os.getcwd())
        self.store_dir: Path = self.base_dir / store_name
        self.commits_path: Path = self.store_dir / COMMITS_LOG
        self.blobs_path: Path = self.store_dir / BLOBS_DIR
        self.head_path: Path = self.store_dir / HEAD_FILE
        self._init_store()

    def _init_store(self) -> None:
        if self.store_dir.exists():
            log.debug("Store already exists at %s", self.store_dir)
        else:
            self.store_dir.mkdir(parents=True)
            self.blobs_path.mkdir()
            log.debug("Initialised new store at %s", self.store_dir)
