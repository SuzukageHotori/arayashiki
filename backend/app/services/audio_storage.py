from contextlib import contextmanager
from fcntl import LOCK_EX, LOCK_NB, flock
from tempfile import gettempdir
from typing import Literal

from boto3.s3.transfer import TransferConfig
from botocore.exceptions import ClientError

StorageProvider = Literal["rustfs", "r2"]
TRANSFER = TransferConfig(use_threads=False)


def work_storage(db, library, work_id):
    return db.audio_storage.find_one({"_id": f"{library}/{work_id}"}) or {}


def storage_status(entry):
    return {"storage": entry.get("provider", "rustfs"), "migration": entry.get("migration")}


def storage_moving(entry):
    return entry.get("migration", {}).get("state") in ("queued", "copying")


@contextmanager
def audio_storage_lock(library, work_id, *, wait=True, operation="storage"):
    # Storage operations in the API container share a bounded set of locks.
    with open(f"{gettempdir()}/{library}-{operation}-{work_id[:2]}.lock", "a") as lock:
        flock(lock, LOCK_EX if wait else LOCK_EX | LOCK_NB)
        yield


def purge_audio_files(s3, bucket, prefix, *, check_versioning=True):
    scope = {"Bucket": bucket, "Prefix": prefix}
    # Re-list the first page after each batch, also verifying that cleanup is complete.
    while uploads := s3.list_multipart_uploads(**scope).get("Uploads"):
        for upload in uploads:
            s3.abort_multipart_upload(Bucket=bucket, Key=upload["Key"], UploadId=upload["UploadId"])

    versioned = check_versioning and s3.get_bucket_versioning(Bucket=bucket).get("Status") in ("Enabled", "Suspended")
    while True:
        if versioned:
            page = s3.list_object_versions(**scope)
            objects = [{"Key": obj["Key"], "VersionId": obj["VersionId"]}
                       for obj in page.get("Versions", []) + page.get("DeleteMarkers", [])]
        else:
            objects = [{"Key": obj["Key"]} for obj in s3.list_objects_v2(**scope).get("Contents", [])]
        if not objects:
            return
        result = s3.delete_objects(Bucket=bucket, Delete={"Objects": objects})
        if errors := result.get("Errors"):
            raise ClientError({"Error": errors[0]}, "DeleteObjects")
