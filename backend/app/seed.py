import json
import os
from datetime import datetime, timezone
from pathlib import Path
from time import sleep

from botocore.exceptions import BotoCoreError, ClientError
from pymongo.errors import PyMongoError

from app.config import settings
from app.services.accounts import password_hash
from app.services.journal_covers import journal_cover_key, migrate_journal_covers
from app.services.resources import resources

DATA = Path(__file__).resolve().parents[1] / "data"


def initialize():
    bucket = settings().s3_bucket
    with resources() as (db, s3):
        initial_password = os.environ.get("ADMIN_INITIAL_PASSWORD")
        if initial_password and not db.accounts.find_one({"_id": "admin"}, {"_id": 1}):
            db.accounts.update_one({"_id": "admin"}, {"$setOnInsert": {
                "password": password_hash(initial_password), "created": datetime.now(timezone.utc)
            }}, upsert=True)
        db.comments.create_index([("slug", 1), ("status", 1), ("_id", -1)])
        db.comments.create_index([("status", 1), ("_id", -1)])
        db.articles.create_index("slug", unique=True)
        db.novel_chapters.create_index([("book", 1), ("created", 1)])
        db.audio_storage.create_index("migration.state", sparse=True)
        db.audio_storage.create_index("cleanup.after", sparse=True)
        if bucket not in {b["Name"] for b in s3.list_buckets()["Buckets"]}:
            s3.create_bucket(Bucket=bucket)
        migrate_journal_covers(s3, bucket)
        for article in json.loads((DATA / "articles.json").read_text()):
            image = DATA / Path(article["cover"]).name
            key = journal_cover_key(image.name)
            try:
                s3.head_object(Bucket=bucket, Key=key)
            except ClientError as exc:
                if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
                    raise
                s3.upload_file(str(image), bucket, key, ExtraArgs={"ContentType": "image/jpeg"})
            db.articles.update_one({"slug": article["slug"]}, {"$setOnInsert": article}, upsert=True)


if __name__ == "__main__":
    for attempt in range(30):
        try:
            initialize()
            break
        except (BotoCoreError, ClientError, PyMongoError):
            if attempt == 29:
                raise
            sleep(2)
