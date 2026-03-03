from abc import ABC, abstractmethod
from typing import BinaryIO, Iterator


class StorageBackend(ABC):
    @abstractmethod
    def save(self, name: str, content: BinaryIO | bytes) -> str:
        pass

    @abstractmethod
    def delete(self, name: str) -> bool:
        pass

    @abstractmethod
    def exists(self, name: str) -> bool:
        pass

    @abstractmethod
    def size(self, name: str) -> int:
        pass

    @abstractmethod
    def open(self, name: str) -> BinaryIO:
        pass

    @abstractmethod
    def read_chunks(self, name: str, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
        pass

    @abstractmethod
    def url(self, name: str) -> str:
        pass

    @abstractmethod
    def path(self, name: str) -> str | None:
        pass

    @abstractmethod
    def init_chunk_upload(self, final_name: str, total_size: int) -> bool:
        pass

    @abstractmethod
    def write_chunk_part(self, final_name: str, index: int, offset: int, content: BinaryIO | bytes) -> bool:
        pass

    @abstractmethod
    def chunk_part_exists(self, final_name: str, index: int) -> bool:
        pass

    @abstractmethod
    def finalize_chunk_upload(self, final_name: str, total_size: int) -> bool:
        pass

    @abstractmethod
    def cleanup_chunk_upload(self, final_name: str) -> bool:
        pass

    @abstractmethod
    def get_sha256(self, name: str) -> str:
        pass
