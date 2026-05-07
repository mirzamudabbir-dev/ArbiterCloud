"""Sync boto3 wrapper for MinIO / S3 — used only from worker processes."""
from typing import Any

import boto3
from botocore.exceptions import ClientError

from app.config import Settings


def _client() -> Any:
    s = Settings()
    return boto3.client(
        "s3",
        endpoint_url=s.s3_endpoint,
        aws_access_key_id=s.s3_access_key,
        aws_secret_access_key=s.s3_secret_key,
        region_name="us-east-1",
    )


def _ensure_bucket(client: Any, bucket: str) -> None:
    try:
        client.head_bucket(Bucket=bucket)
    except ClientError:
        client.create_bucket(Bucket=bucket)


def upload_bytes(key: str, data: bytes, content_type: str) -> None:
    s = Settings()
    c = _client()
    _ensure_bucket(c, s.s3_bucket)
    c.put_object(Bucket=s.s3_bucket, Key=key, Body=data, ContentType=content_type)


def generate_presigned_url(key: str, expires_in: int = 86_400) -> str:
    s = Settings()
    c = _client()
    url: str = c.generate_presigned_url(
        "get_object",
        Params={"Bucket": s.s3_bucket, "Key": key},
        ExpiresIn=expires_in,
    )
    return url
