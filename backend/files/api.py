import secrets
from urllib.parse import quote

from django.db.models import F
from django.http import Http404, StreamingHttpResponse
from ninja import File, Form, Router, Schema
from ninja.files import UploadedFile
from ninja.security import django_auth

from .models import ChunkUpload, StoredFile
from .storage import get_storage_backend

router = Router(tags=["files"])


class UploadResponse(Schema):
    code: str
    filename: str
    size: int


class FileItem(Schema):
    code: str
    original_name: str
    size: int
    sha256: str
    uploaded_at: str


class ChunkInitIn(Schema):
    filename: str
    size: int
    chunk_size: int
    content_type: str | None = None
    total_chunks: int


class ChunkInitOut(Schema):
    upload_id: str


def _generate_code() -> str:
    alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    for _ in range(20):
        code = "".join(secrets.choice(alphabet) for _ in range(12))
        if not StoredFile.objects.filter(code=code).exists():
            return code
    raise RuntimeError("Failed to generate unique file code")


storage = get_storage_backend()


@router.get("", response=list[FileItem], auth=django_auth)
def list_files(request):
    qs = StoredFile.objects.all().order_by("-uploaded_at")
    return [
        FileItem(
            code=f.code,
            original_name=f.original_name,
            size=f.size,
            sha256=f.sha256,
            uploaded_at=f.uploaded_at.isoformat(),
        )
        for f in qs
    ]


@router.post("/upload", response=UploadResponse)
def upload_file(request, file: UploadedFile = File(...)):
    code = _generate_code()
    filename = storage.generate_filename()
    
    storage.save(filename, file)
    
    sha256 = storage.get_sha256(filename)
    size = storage.size(filename)
    
    stored = StoredFile(
        code=code,
        original_name=file.name,
        content_type=getattr(file, "content_type", "") or "",
        size=size,
        sha256=sha256,
        file=f"uploads/{filename}",
    )
    stored.save()
    
    return UploadResponse(code=stored.code, filename=stored.original_name, size=stored.size)


@router.post("/chunk/init", response=ChunkInitOut)
def chunk_init(request, payload: ChunkInitIn):
    import uuid
    upload_id = uuid.uuid4().hex
    final_filename = storage.generate_filename()

    storage.init_chunk_upload(final_filename, payload.size)

    ChunkUpload.objects.create(
        upload_id=upload_id,
        original_name=payload.filename,
        content_type=payload.content_type or "",
        total_size=payload.size,
        chunk_size=payload.chunk_size,
        total_chunks=payload.total_chunks,
        final_filename=final_filename,
    )
    return ChunkInitOut(upload_id=upload_id)


@router.post("/chunk/{upload_id}/part")
def chunk_part(
    request,
    upload_id: str,
    index: int = Form(...),
    chunk: UploadedFile = File(...),
):
    try:
        chunk_upload = ChunkUpload.objects.get(upload_id=upload_id)
    except ChunkUpload.DoesNotExist:
        raise Http404("upload_id not found")

    if index < 0 or index >= chunk_upload.total_chunks:
        raise Http404("invalid chunk index")

    if storage.chunk_part_exists(chunk_upload.final_filename, index):
        return {"ok": True}

    offset = index * chunk_upload.chunk_size
    storage.write_chunk_part(chunk_upload.final_filename, index, offset, chunk)

    chunk_upload.uploaded_chunks = F("uploaded_chunks") + 1
    chunk_upload.save(update_fields=["uploaded_chunks"])

    return {"ok": True}


@router.post("/chunk/{upload_id}/complete", response=UploadResponse)
def chunk_complete(request, upload_id: str):
    try:
        chunk_upload = ChunkUpload.objects.get(upload_id=upload_id)
    except ChunkUpload.DoesNotExist:
        raise Http404("upload_id not found")

    code = _generate_code()
    filename = chunk_upload.final_filename

    storage.finalize_chunk_upload(filename, chunk_upload.total_size)

    sha256 = storage.get_sha256(filename)
    size = storage.size(filename)

    stored = StoredFile(
        code=code,
        original_name=chunk_upload.original_name,
        content_type=chunk_upload.content_type,
        size=size,
        sha256=sha256,
        file=f"uploads/{filename}",
    )
    stored.save()

    storage.cleanup_chunk_upload(filename)
    chunk_upload.delete()

    return UploadResponse(code=stored.code, filename=stored.original_name, size=stored.size)


@router.get("/{code}/download")
def download_file(request, code: str):
    try:
        stored = StoredFile.objects.get(code=code)
    except StoredFile.DoesNotExist as e:
        raise Http404("file not found") from e

    filename = stored.file.name
    if filename.startswith("uploads/"):
        filename = filename[8:]

    encoded_filename = quote(stored.original_name, safe="")

    response = StreamingHttpResponse(
        storage.read_chunks(filename),
        content_type=stored.content_type or "application/octet-stream",
    )
    response["Content-Disposition"] = f"attachment; filename*=UTF-8''{encoded_filename}"
    return response


@router.delete("/{code}", auth=django_auth)
def delete_file(request, code: str):
    try:
        stored = StoredFile.objects.get(code=code)
    except StoredFile.DoesNotExist as e:
        raise Http404("file not found") from e

    stored.delete()
    return {"ok": True}
