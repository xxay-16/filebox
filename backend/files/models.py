import uuid

from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver


def _upload_to(instance, filename):
    return f"uploads/{uuid.uuid4().hex}"


class StoredFile(models.Model):
    code = models.CharField(max_length=32, unique=True, db_index=True)
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=255, blank=True)
    size = models.BigIntegerField()
    sha256 = models.CharField(max_length=64, blank=True)
    file = models.FileField(upload_to=_upload_to)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.code} - {self.original_name}"


@receiver(post_delete, sender=StoredFile)
def delete_file_on_model_delete(sender, instance, **kwargs):
    from files.storage import storage

    filename = instance.file.name
    if filename.startswith("uploads/"):
        filename = filename[8:]

    if filename:
        storage.delete(filename)


class ChunkUpload(models.Model):
    upload_id = models.CharField(max_length=64, unique=True, db_index=True)
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=255, blank=True)
    total_size = models.BigIntegerField()
    chunk_size = models.BigIntegerField(default=0)
    total_chunks = models.IntegerField()
    uploaded_chunks = models.IntegerField(default=0)
    final_filename = models.CharField(max_length=64, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.upload_id} - {self.original_name}"
