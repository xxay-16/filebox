import hashlib
import uuid
from io import BytesIO
from typing import BinaryIO, Iterator

from .base import StorageBackend


class WebDAVStorageBackend(StorageBackend):
    def __init__(
        self,
        webdav_url: str,
        username: str | None = None,
        password: str | None = None,
        upload_path: str = "uploads",
        tmp_path: str = "tmp_uploads",
    ):
        self.webdav_url = webdav_url.rstrip("/")
        self.username = username
        self.password = password
        self.upload_path = upload_path
        self.tmp_path = tmp_path
        self._client = None

    @property
    def client(self):
        if self._client is None:
            try:
                from webdav3.client import Client
                options = {
                    "webdav_hostname": self.webdav_url,
                    "webdav_root": "/",
                }
                if self.username:
                    options["webdav_login"] = self.username
                if self.password:
                    options["webdav_password"] = self.password
                self._client = Client(options)
            except ImportError:
                raise RuntimeError(
                    "webdavclient3 is required for WebDAV storage. Install it with: pip install webdavclient3"
                )
        return self._client

    def _get_upload_remote_path(self, name: str) -> str:
        return f"{self.upload_path}/{name}"

    def _get_tmp_remote_path(self, upload_id: str) -> str:
        return f"{self.tmp_path}/{upload_id}"

    def save(self, name: str, content: BinaryIO | bytes) -> str:
        remote_path = self._get_upload_remote_path(name)
        
        if isinstance(content, bytes):
            buffer = BytesIO(content)
        else:
            buffer = BytesIO(content.read())
        
        self.client.mkdir(self.upload_path)
        self.client.upload_to(buff=buffer, remote_path=remote_path)
        return name

    def delete(self, name: str) -> bool:
        remote_path = self._get_upload_remote_path(name)
        try:
            if self.client.check(remote_path):
                self.client.clean(remote_path)
                return True
        except Exception:
            pass
        return False

    def exists(self, name: str) -> bool:
        remote_path = self._get_upload_remote_path(name)
        try:
            return self.client.check(remote_path)
        except Exception:
            return False

    def size(self, name: str) -> int:
        remote_path = self._get_upload_remote_path(name)
        try:
            info = self.client.info(remote_path)
            return int(info.get("size", 0))
        except Exception:
            return 0

    def open(self, name: str) -> BinaryIO:
        remote_path = self._get_upload_remote_path(name)
        buffer = BytesIO()
        self.client.download_from(buff=buffer, remote_path=remote_path)
        buffer.seek(0)
        return buffer

    def read_chunks(self, name: str, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
        file_obj = self.open(name)
        while chunk := file_obj.read(chunk_size):
            yield chunk

    def url(self, name: str) -> str:
        return f"{self.webdav_url}/{self.upload_path}/{name}"

    def path(self, name: str) -> str | None:
        return None

    def save_chunk_part(self, upload_id: str, index: int, content: BinaryIO | bytes) -> bool:
        tmp_dir = self._get_tmp_remote_path(upload_id)
        part_name = f"{index:08d}.part"
        remote_path = f"{tmp_dir}/{part_name}"
        
        try:
            self.client.mkdir(tmp_dir)
        except Exception:
            pass
        
        if isinstance(content, bytes):
            buffer = BytesIO(content)
        else:
            buffer = BytesIO(content.read())
        
        self.client.upload_to(buff=buffer, remote_path=remote_path)
        return True

    def chunk_part_exists(self, upload_id: str, index: int) -> bool:
        tmp_dir = self._get_tmp_remote_path(upload_id)
        part_name = f"{index:08d}.part"
        remote_path = f"{tmp_dir}/{part_name}"
        try:
            return self.client.check(remote_path)
        except Exception:
            return False

    def assemble_chunks(self, upload_id: str, total_chunks: int, final_name: str) -> str:
        tmp_dir = self._get_tmp_remote_path(upload_id)
        
        for i in range(total_chunks):
            if not self.chunk_part_exists(upload_id, i):
                raise FileNotFoundError(f"Missing chunk: {i}")
        
        assembled = BytesIO()
        for i in range(total_chunks):
            part_name = f"{i:08d}.part"
            remote_path = f"{tmp_dir}/{part_name}"
            buffer = BytesIO()
            self.client.download_from(buff=buffer, remote_path=remote_path)
            buffer.seek(0)
            assembled.write(buffer.read())
        
        assembled.seek(0)
        return self.save(final_name, assembled)

    def cleanup_chunks(self, upload_id: str) -> bool:
        tmp_dir = self._get_tmp_remote_path(upload_id)
        try:
            self.client.clean(tmp_dir)
            return True
        except Exception:
            return False

    def get_sha256(self, name: str) -> str:
        file_obj = self.open(name)
        h = hashlib.sha256()
        while chunk := file_obj.read(1024 * 1024):
            h.update(chunk)
        return h.hexdigest()

    def generate_filename(self) -> str:
        return uuid.uuid4().hex
