from django.contrib import admin

from .models import ChunkUpload, StoredFile


@admin.register(StoredFile)
class StoredFileAdmin(admin.ModelAdmin):
    list_display = ("code", "original_name", "size", "uploaded_at")
    search_fields = ("code", "original_name", "sha256")
    ordering = ("-uploaded_at",)


@admin.register(ChunkUpload)
class ChunkUploadAdmin(admin.ModelAdmin):
    list_display = ("upload_id", "original_name", "total_size", "uploaded_chunks", "total_chunks", "created_at")
    search_fields = ("upload_id", "original_name")
    ordering = ("-created_at",)
