import hashlib
import logging
from typing import Optional
from .init_et import InitET, Path

log = logging.getLogger(__name__)

class Blobber:
    def __init__(self, init: InitET) -> None:
        self.blobs_path = init.blobs_path

    def _blob_path(self, blob_hash: str) -> Path:
        return self.blobs_path / blob_hash[:2] / blob_hash

    def save_blob(self, file_path: Path) -> Optional[str]:
        if not file_path.exists():
            log.debug("File not found: %s", file_path)
            return None

        content: bytes = file_path.read_bytes()
        blob_hash: str = hashlib.sha256(content).hexdigest()

        dest = self._blob_path(blob_hash)
        dest.parent.mkdir(parents=True, exist_ok=True)

        if not dest.exists():
            dest.write_bytes(content)
            log.debug("Stored new blob: %s...", blob_hash[:12])
        else:
            log.debug("Blob already exists: %s...", blob_hash[:12])

        return blob_hash

    def load_blob(self, blob_hash: str) -> Optional[bytes]:
        path = self._blob_path(blob_hash)
        if not path.exists():
            log.debug("Blob not found: %s", blob_hash)
            return None
        return path.read_bytes()
