import hashlib
from typing import Optional
import boto3
import streamlit as st


def archive_bytes_to_s3(file_bytes: bytes, object_key: str, content_type: str = "application/octet-stream") -> Optional[str]:
    """Archives raw CSV/Excel uploads or PDF reports to Supabase S3 or AWS S3 when enabled."""
    s3_cfg = st.secrets.get("s3", {})
    if not s3_cfg or not s3_cfg.get("ENABLED", False):
        return None

    client = boto3.client(
        "s3",
        endpoint_url=s3_cfg.get("ENDPOINT_URL") or None,
        region_name=s3_cfg.get("REGION", "ap-south-1"),
        aws_access_key_id=s3_cfg["ACCESS_KEY_ID"],
        aws_secret_access_key=s3_cfg["SECRET_ACCESS_KEY"],
    )
    sha256 = hashlib.sha256(file_bytes).hexdigest()
    client.put_object(
        Bucket=s3_cfg["BUCKET"],
        Key=object_key,
        Body=file_bytes,
        ContentType=content_type,
        Metadata={"sha256": sha256},
    )
    return f"s3://{s3_cfg['BUCKET']}/{object_key}"