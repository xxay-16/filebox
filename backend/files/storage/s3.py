import hashlib
from io import BytesIO
from typing import BinaryIO, Iterator

from .base import StorageBackend


class S3StorageBackend(StorageBackend):
    def __init__(
        self,
        bucket_name: str,
        endpoint_url: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        region: str = "us-east-1",
    ):
        self.bucket_name = bucket_name
        self.endpoint_url = endpoint_url
        self.access_key = access_key
        self.secret_key = secret_key
        self.region = region
        self._client = None

    @property
    def client(self):
        if self._client is None:
            try:
                import boto3
                self._client = boto3.client(
                    "s3",
                    endpoint_url=self.endpoint_url,
                    aws_access_key_id=self.access_key,
                    aws_secret_access_key=self.secret_key,
                    region_name=self.region,
                )
            except ImportError:
                raise RuntimeError("boto3 is required for S3 storage. Install it with: pip install boto3")
        return self._client

    def save(self, name: str, content: BinaryIO | bytes) -> str:
        if isinstance(content, bytes):
            body = content
        else:
            body = content.read()
        
        self.client.put_object(Bucket=self.bucket_name, Key=f"uploads/{name}", Body=body)
        return name

    def delete(self, name: str) -> bool:
        try:
            self.client.delete_object(Bucket=self.bucket_name, Key=f"uploads/{name}")
            return True
        except Exception:
            return False

    def exists(self, name: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket_name, Key=f"uploads/{name}")
            return True
        except Exception:
            return False

    def size(self, name: str) -> int:
        try:
            response = self.client.head_object(Bucket=self.bucket_name, Key=f"uploads/{name}")
            return response.get("ContentLength", 0)
        except Exception:
            return 0

    def open(self, name: str) -> BinaryIO:
        response = self.client.get_object(Bucket=self.bucket_name, Key=f"uploads/{name}")
        return BytesIO(response["Body"].read())

    def read_chunks(self, name: str, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
        response = self.client.get_object(Bucket=self.bucket_name, Key=f"uploads/{name}")
        body = response["Body"]
        for chunk in body.iter_chunks(chunk_size=chunk_size):
            yield chunk

    def url(self, name: str) -> str:
        if self.endpoint_url:
            return f"{self.endpoint_url}/{self.bucket_name}/uploads/{name}"
        return f"https://{self.bucket_name}.s3.{self.region}.amazonaws.com/uploads/{name}"

    def path(self, name: str) -> str | None:
        return None

    def save_chunk_part(self, upload_id: str, index: int, content: BinaryIO | bytes) -> bool:
        if isinstance(content, bytes):
            body = content
        else:
            body = content.read()
        
        self.client.put_object(
            Bucket=self.bucket_name,
            Key=f"tmp_uploads/{upload_id}/{index:08d}.part",
            Body=body,
        )
        return True

    def chunk_part_exists(self, upload_id: str, index: int) -> bool:
        try:
            self.client.head_object(
                Bucket=self.bucket_name,
                Key=f"tmp_uploads/{upload_id}/{index:08d}.part",
            )
            return True
        except Exception:
            return False

    def assemble_chunks(self, upload_id: str, total_chunks: int, final_name: str) -> str:
        from boto3.s3.transfer import TransferConfig
        
        parts = []
        for i in range(total_chunks):
            if not self.chunk_part_exists(upload_id, i):
                raise FileNotFoundError(f"Missing chunk: {i}")
            parts.append({"Key": f"tmp_uploads/{upload_id}/{i:08d}.part"})

        multipart_upload = self.client.create_multipart_upload(
            Bucket=self.bucket_name,
            Key=f"uploads/{final_name}",
        )
        upload_id_s3 = multipart_upload["UploadId"]

        try:
            uploaded_parts = []
            for i, part in enumerate(parts, 1):
                response = self.client.upload_part_copy(
                    Bucket=self.bucket_name,
                    Key=f"uploads/{final_name}",
                    PartNumber=i,
                    UploadId=upload_id_s3,
                    CopySource={"Bucket": self.bucket_name, "Key": part["Key"]},
                )
                uploaded_parts.append(
                    {
                        "PartNumber": i,
                        "ETag": response["CopyPartResult"]["ETag"],
                    }
                )

            self.client.complete_multipart_upload(
                Bucket=self.bucket_name,
                Key=f"uploads/{final_name}",
                UploadId=upload_id_s3,
                MultipartUpload={"Parts": uploaded_parts},
            )
        except Exception as e:
            self.client.abort_multipart_upload(
                Bucket=self.bucket_name,
                Key=f"uploads/{final_name}",
                UploadId=upload_id_s3,
            )
            raise e

        return final_name

    def cleanup_chunks(self, upload_id: str) -> bool:
        try:
            response = self.client.list_objects_v2(
                Bucket=self.bucket_name,
                Prefix=f"tmp_uploads/{upload_id}/",
            )
            
            if "Contents" in response:
                for obj in response["Contents"]:
                    self.client.delete_object(Bucket=self.bucket_name, Key=obj["Key"])
            return True
        except Exception:
            return False

    def get_sha256(self, name: str) -> str:
        response = self.client.get_object(Bucket=self.bucket_name, Key=f"uploads/{name}")
        body = response["Body"].read()
        
        h = hashlib.sha256()
        h.update(body)
        return h.hexdigest()

    def generate_filename(self) -> str:
        import uuid
        return uuid.uuid4().hex
