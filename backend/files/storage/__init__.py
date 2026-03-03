from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .base import StorageBackend
from .local import LocalStorageBackend
from .s3 import S3StorageBackend
from .webdav import WebDAVStorageBackend


def get_storage_backend() -> StorageBackend:
    storage_config = getattr(settings, "FILE_STORAGE", {})
    backend_type = storage_config.get("BACKEND", "local")

    if backend_type == "local":
        return LocalStorageBackend()
    elif backend_type == "s3":
        return S3StorageBackend(
            bucket_name=storage_config.get("BUCKET_NAME"),
            endpoint_url=storage_config.get("ENDPOINT_URL"),
            access_key=storage_config.get("ACCESS_KEY"),
            secret_key=storage_config.get("SECRET_KEY"),
            region=storage_config.get("REGION", "us-east-1"),
        )
    elif backend_type == "webdav":
        return WebDAVStorageBackend(
            webdav_url=storage_config.get("WEBDAV_URL"),
            username=storage_config.get("USERNAME"),
            password=storage_config.get("PASSWORD"),
            upload_path=storage_config.get("UPLOAD_PATH", "uploads"),
            tmp_path=storage_config.get("TMP_PATH", "tmp_uploads"),
        )
    else:
        raise ImproperlyConfigured(f"Unknown storage backend: {backend_type}")


__all__ = [
    "StorageBackend",
    "LocalStorageBackend",
    "S3StorageBackend",
    "WebDAVStorageBackend",
    "get_storage_backend",
]
