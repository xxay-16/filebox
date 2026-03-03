import hashlib
import os
import shutil
import uuid
from pathlib import Path
from typing import BinaryIO, Iterator

from django.conf import settings

from .base import StorageBackend


class LocalStorageBackend(StorageBackend):
    def __init__(self):
        self.media_root = Path(settings.MEDIA_ROOT)
        self.uploads_dir = self.media_root / "uploads"
        self.chunks_meta_dir = self.media_root / "chunks_meta"
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.chunks_meta_dir.mkdir(parents=True, exist_ok=True)

    def _get_upload_path(self, name: str) -> Path:
        return self.uploads_dir / name

    def _get_meta_path(self, name: str) -> Path:
        return self.chunks_meta_dir / f"{name}.meta"

    def save(self, name: str, content: BinaryIO | bytes) -> str:
        path = self._get_upload_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        if isinstance(content, bytes):
            with open(path, "wb") as f:
                f.write(content)
        else:
            with open(path, "wb") as f:
                shutil.copyfileobj(content, f, length=1024 * 1024)
        
        return name

    def delete(self, name: str) -> bool:
        path = self._get_upload_path(name)
        if path.exists():
            path.unlink()
            return True
        return False

    def exists(self, name: str) -> bool:
        return self._get_upload_path(name).exists()

    def size(self, name: str) -> int:
        path = self._get_upload_path(name)
        if path.exists():
            return path.stat().st_size
        return 0

    def open(self, name: str) -> BinaryIO:
        path = self._get_upload_path(name)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {name}")
        return open(path, "rb")

    def read_chunks(self, name: str, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
        path = self._get_upload_path(name)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {name}")
        
        with open(path, "rb") as f:
            while chunk := f.read(chunk_size):
                yield chunk

    def url(self, name: str) -> str:
        return f"{settings.MEDIA_URL}uploads/{name}"

    def path(self, name: str) -> str | None:
        file_path = self._get_upload_path(name)
        if file_path.exists():
            return str(file_path)
        return None

    def init_chunk_upload(self, final_name: str, total_size: int) -> bool:
        final_path = self._get_upload_path(final_name)
        final_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(final_path, "wb") as f:
            f.seek(total_size - 1)
            f.write(b"\0")
        
        meta_path = self._get_meta_path(final_name)
        meta_path.parent.mkdir(parents=True, exist_ok=True)
        meta_path.write_text("")
        
        return True

    def write_chunk_part(self, final_name: str, index: int, offset: int, content: BinaryIO | bytes) -> bool:
        final_path = self._get_upload_path(final_name)
        
        with open(final_path, "r+b") as f:
            f.seek(offset)
            if isinstance(content, bytes):
                f.write(content)
            else:
                shutil.copyfileobj(content, f, length=1024 * 1024)
        
        meta_path = self._get_meta_path(final_name)
        with open(meta_path, "a") as f:
            f.write(f"{index}\n")
        
        return True

    def chunk_part_exists(self, final_name: str, index: int) -> bool:
        meta_path = self._get_meta_path(final_name)
        if not meta_path.exists():
            return False
        
        uploaded_chunks = set(int(line.strip()) for line in meta_path.read_text().strip().split("\n") if line.strip())
        return index in uploaded_chunks

    def finalize_chunk_upload(self, final_name: str, total_size: int) -> bool:
        final_path = self._get_upload_path(final_name)
        
        if final_path.exists():
            actual_size = final_path.stat().st_size
            if actual_size != total_size:
                final_path.unlink()
                raise ValueError(f"File size mismatch: expected {total_size}, got {actual_size}")
            return True
        return False

    def cleanup_chunk_upload(self, final_name: str) -> bool:
        meta_path = self._get_meta_path(final_name)
        if meta_path.exists():
            meta_path.unlink()
            return True
        return False

    def get_sha256(self, name: str) -> str:
        path = self._get_upload_path(name)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {name}")
        
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()

    def generate_filename(self) -> str:
        return uuid.uuid4().hex
