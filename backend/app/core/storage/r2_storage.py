"""Cloudflare R2 storage backend (Open Item #3, resolved: R2 chosen over
Replit-native/local storage for its free tier and private-by-default
access model — see `factory.py`).

R2 exposes an S3-compatible API, so this uses the AWS SDK (`boto3`)
pointed at R2's endpoint rather than an R2-specific client library.
"""

import boto3
from botocore.client import Config as BotoConfig
from botocore.exceptions import BotoCoreError, ClientError

from app.core.storage.base import StorageBackend, StorageError

PRESIGNED_URL_EXPIRY_SECONDS = 3600  # 1 hour — short-lived, re-requested by callers as needed.


class R2Storage(StorageBackend):
    """Stores files in a Cloudflare R2 bucket via its S3-compatible API.

    Objects are private by default (no public bucket URL is ever handed
    out) — `get_url` returns a short-lived presigned GET URL instead, per
    the access-controlled storage requirement in `ARCHITECTURE.md` §9.
    """

    def __init__(
        self,
        account_id: str,
        access_key_id: str,
        secret_access_key: str,
        bucket_name: str,
    ) -> None:
        self._bucket = bucket_name
        self._client = boto3.client(
            "s3",
            endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            config=BotoConfig(signature_version="s3v4"),
            region_name="auto",
        )

    def save(self, key: str, data: bytes) -> str:
        try:
            self._client.put_object(Bucket=self._bucket, Key=key, Body=data)
        except (ClientError, BotoCoreError) as exc:
            raise StorageError(f"Could not write {key!r} to R2 storage.") from exc
        return key

    def read(self, storage_reference: str) -> bytes:
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=storage_reference)
            return response["Body"].read()
        except (ClientError, BotoCoreError) as exc:
            raise StorageError(f"Could not read {storage_reference!r} from R2 storage.") from exc

    def get_url(self, storage_reference: str) -> str:
        return self._client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._bucket, "Key": storage_reference},
            ExpiresIn=PRESIGNED_URL_EXPIRY_SECONDS,
        )

    def delete(self, storage_reference: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=storage_reference)

    def exists(self, storage_reference: str) -> bool:
        try:
            self._client.head_object(Bucket=self._bucket, Key=storage_reference)
            return True
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey"):
                return False
            raise
