from contextlib import contextmanager

import boto3
from botocore.config import Config
from pymongo import MongoClient

from app.config import settings


def s3_client(endpoint, region, access_key, secret_key, **options):
    return boto3.client(
        "s3", endpoint_url=endpoint, region_name=region,
        aws_access_key_id=access_key, aws_secret_access_key=secret_key,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"},
                      connect_timeout=3, read_timeout=10, retries={"max_attempts": 1}, **options),
    )


@contextmanager
def resources():
    config = settings()
    mongo = MongoClient(config.mongo_uri, serverSelectionTimeoutMS=3000)
    s3 = s3_client(config.s3_endpoint, "us-east-1", config.s3_access_key, config.s3_secret_key)
    try:
        yield mongo[config.mongo_database], s3
    finally:
        s3.close()
        mongo.close()


@contextmanager
def audio_stores(rustfs):
    config = settings()
    stores = {"rustfs": (rustfs, config.s3_bucket)}
    if not all((config.r2_account_id, config.r2_bucket, config.r2_access_key, config.r2_secret_key)):
        yield stores
        return
    r2 = s3_client(f"https://{config.r2_account_id}.r2.cloudflarestorage.com", "auto",
                   config.r2_access_key, config.r2_secret_key,
                   request_checksum_calculation="when_required", response_checksum_validation="when_required")
    try:
        yield {**stores, "r2": (r2, config.r2_bucket)}
    finally:
        r2.close()
