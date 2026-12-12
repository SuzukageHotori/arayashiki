from contextlib import closing
from hashlib import sha256

from botocore.exceptions import ClientError


def journal_cover_key(filename):
    return f"journal/{filename}"


def object_digest(s3, bucket, key, **conditions):
    response = s3.get_object(Bucket=bucket, Key=key, **conditions)
    digest = sha256()
    with closing(response["Body"]) as stream:
        for chunk in stream.iter_chunks(128 * 1024):
            digest.update(chunk)
    return digest.digest()


def migrate_journal_covers(s3, bucket):
    pages = s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix="covers/")
    for page in pages:
        for entry in page.get("Contents", []):
            source = entry["Key"]
            destination = journal_cover_key(source.removeprefix("covers/"))
            etag = entry["ETag"]
            try:
                s3.copy_object(Bucket=bucket, Key=destination, IfNoneMatch="*",
                               CopySource={"Bucket": bucket, "Key": source}, CopySourceIfMatch=etag)
            except ClientError as exc:
                # A previous run may already have copied this key.
                if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 412:
                    raise
            if object_digest(s3, bucket, source, IfMatch=etag) != object_digest(s3, bucket, destination):
                raise RuntimeError(f"封面迁移内容不一致，已保留原文件：{source}")
            s3.delete_object(Bucket=bucket, Key=source, IfMatch=etag)
