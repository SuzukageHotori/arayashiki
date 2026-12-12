from contextlib import closing
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from logging import getLogger
from tempfile import TemporaryFile

from boto3.exceptions import S3UploadFailedError
from botocore.exceptions import BotoCoreError, ClientError
from pymongo.errors import PyMongoError

from app.services.audio_storage import TRANSFER, audio_storage_lock, purge_audio_files, storage_moving

logger = getLogger(__name__)
COPY_ERRORS = (BotoCoreError, ClientError, S3UploadFailedError, OSError, PyMongoError)


def check_stopping(stopping):
    if stopping.is_set():
        raise InterruptedError


def matches_asset(obj, asset, stopping, output=None):
    digest = sha256()
    size = 0
    with closing(obj["Body"]) as body:
        for chunk in body.iter_chunks(1024 * 1024):
            check_stopping(stopping)
            size += len(chunk)
            digest.update(chunk)
            if output is not None:
                output.write(chunk)
    expected = asset["_id"].rsplit("/", 1)[1].split(".", 1)[0]
    return size == asset["size"] and digest.hexdigest() == expected


def copy_asset(asset, library, source, target, stopping):
    src, src_bucket = source
    dst, dst_bucket = target
    key = f"{library}/{asset['_id']}"
    try:
        existing = dst.get_object(Bucket=dst_bucket, Key=key)
    except ClientError as exc:
        if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
            raise
    else:
        if matches_asset(existing, asset, stopping):
            return

    def check_transfer(_bytes):
        check_stopping(stopping)

    with TemporaryFile() as buf:
        original = src.get_object(Bucket=src_bucket, Key=key)
        if not matches_asset(original, asset, stopping, buf):
            raise OSError(f"Source object failed verification: {key}")
        buf.seek(0)
        dst.upload_fileobj(buf, dst_bucket, key, ExtraArgs={"ContentType": original["ContentType"]},
                           Config=TRANSFER, Callback=check_transfer)
    copied = dst.get_object(Bucket=dst_bucket, Key=key)
    if not matches_asset(copied, asset, stopping):
        raise OSError(f"Destination object failed verification: {key}")


def migrate(db, entry, library, work_id, stores, stopping):
    key = {"_id": entry["_id"]}
    source = entry["provider"]
    target = entry["migration"]["target"]
    try:
        if source not in stores or target not in stores:
            raise OSError("Storage provider is unavailable")
        # Match via the asset records so published, draft and staged uploads move together.
        files = list(db[f"{library}_assets"].find({"_id": {"$regex": f"^{work_id}/"}}, {"size": 1}))
        db.audio_storage.update_one(key, {"$set": {"migration.state": "copying", "migration.copied": 0,
                                                  "migration.total": len(files)}})
        for asset in files:
            check_stopping(stopping)
            copy_asset(asset, library, stores[source], stores[target], stopping)
            db.audio_storage.update_one(key, {"$inc": {"migration.copied": 1}})
        check_stopping(stopping)
        db.audio_storage.update_one(key, {"$set": {
            "provider": target,
            "cleanup": {"provider": source, "after": datetime.now(timezone.utc) + timedelta(minutes=1)},
        }, "$unset": {"migration": ""}})
    except InterruptedError:
        # A restarted API picks up copying jobs and verifies any objects already copied.
        return
    except COPY_ERRORS:
        logger.warning("Audio migration failed for %s", entry["_id"], exc_info=True)
        db.audio_storage.update_one({**key, "migration.target": target}, {"$set": {"migration.state": "failed"}})


def cleanup_source(db, entry, stores):
    pending = entry["cleanup"]
    provider = pending["provider"]
    key = {"_id": entry["_id"]}
    try:
        if provider not in stores:
            raise OSError("Storage provider is unavailable")
        s3, bucket = stores[provider]
        purge_audio_files(s3, bucket, entry["_id"] + "/", check_versioning=provider == "rustfs")
        db.audio_storage.update_one(key, {"$unset": {"cleanup": ""}})
    except COPY_ERRORS:
        logger.warning("Audio source cleanup failed for %s", entry["_id"], exc_info=True)
        db.audio_storage.update_one(key, {"$set": {"cleanup.after": datetime.now(timezone.utc) + timedelta(minutes=5)}})


def next_job(db, stores, stopping):
    ready = {"$or": [{"migration.state": {"$in": ["queued", "copying"]}},
                     {"cleanup.after": {"$lte": datetime.now(timezone.utc)}}]}
    with db.audio_storage.find(ready, {"_id": 1}) as jobs:
        for job in jobs:
            check_stopping(stopping)
            library, work_id = job["_id"].split("/")
            try:
                with audio_storage_lock(library, work_id, wait=False, operation="migration"):
                    with audio_storage_lock(library, work_id, wait=False):
                        entry = db.audio_storage.find_one({"_id": job["_id"], **ready})
                        if entry is None:
                            continue
                        if not storage_moving(entry):
                            cleanup_source(db, entry, stores)
                            return True
                    # The queued state blocks file writes and deletion while copying.
                    migrate(db, entry, library, work_id, stores, stopping)
                    return True
            except BlockingIOError:
                continue
    return False


def run_audio_migrations(db, stores, stopping):
    while not stopping.is_set():
        try:
            if next_job(db, stores, stopping):
                continue
        except InterruptedError:
            return
        except COPY_ERRORS:
            logger.warning("Could not process audio storage jobs", exc_info=True)
        stopping.wait(2)
