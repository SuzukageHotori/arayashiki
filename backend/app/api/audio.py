import re
from datetime import datetime, timezone
from hashlib import sha256
from tempfile import TemporaryFile
from typing import Annotated, Literal

from boto3.exceptions import S3UploadFailedError
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator
from pymongo.errors import PyMongoError

from app.api.auth import browser_request, require, session_identity
from app.api.novels import Tag, store_novel_image, write_revision
from app.api.visibility import VISIBLE, Visibility, set_visibility
from app.config import settings
from app.services.audio_storage import (TRANSFER, StorageProvider, audio_storage_lock, purge_audio_files,
                                        storage_moving, storage_status, work_storage)

Id = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{24}$")]
RouteId = Annotated[Id, Path()]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Asset = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}\.(mp3|wav|flac|lrc|vtt|jpg)$")]
AssetPath = Annotated[Asset, Path()]
AUDIO = {"mp3": "audio/mpeg", "wav": "audio/wav", "flac": "audio/flac"}
TYPES = {**AUDIO, "lrc": "text/plain; charset=utf-8", "vtt": "text/vtt; charset=utf-8", "jpg": "image/jpeg"}


class Subtitle(BaseModel):
    name: Name
    file: Asset
    original: Name


class Track(BaseModel):
    id: Id
    title: Name
    file: Asset
    original: Name
    subtitles: list[Subtitle] = Field(default_factory=list, max_length=24)


class Folder(BaseModel):
    id: Id
    title: Name
    tracks: list[Track] = Field(default_factory=list, max_length=250)
    pending: list[Subtitle] = Field(default_factory=list, max_length=500)


class Picture(BaseModel):
    file: Asset
    alt: str = Field(default="", max_length=200)


class WorkEdit(BaseModel):
    revision: int | None = Field(ge=1)
    action: Literal["draft", "publish"]
    storage: StorageProvider | None = None
    title: Name
    summary: str = Field(default="", max_length=3000)
    tags: list[Tag] = Field(default_factory=list, max_length=24)
    cover: Asset | None = None
    gallery: list[Picture] = Field(default_factory=list, max_length=100)
    folders: list[Folder] = Field(default_factory=list, max_length=40)

    @field_validator("tags")
    @classmethod
    def unique_tags(cls, values):
        return list(dict.fromkeys(values))

    @model_validator(mode="after")
    def check_directory(self):
        tracks = [track for folder in self.folders for track in folder.tracks]
        if len(tracks) > 500 or len({t.id for t in tracks}) != len(tracks):
            raise ValueError("最多可保存 500 条音轨，音轨编号必须唯一")
        if len({f.id for f in self.folders}) != len(self.folders):
            raise ValueError("文件夹编号必须唯一")
        return self


class AlbumEdit(WorkEdit):
    artist: str = Field(default="", max_length=160)


class AsmrEdit(WorkEdit):
    voice_actors: list[Tag] = Field(default_factory=list, max_length=24)
    rj_code: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, max_length=32,
                                             pattern=r"^(?:[RrVv][Jj][0-9]+)?$")] = ""

    @field_validator("voice_actors")
    @classmethod
    def unique_actors(cls, values):
        return list(dict.fromkeys(values))


class StorageEdit(BaseModel):
    storage: StorageProvider


def public_query(work_id):
    return {"_id": work_id, "public": {"$exists": True}, **VISIBLE}


def get_work(collection, work_id, *, public=False):
    work = collection.find_one(public_query(work_id) if public else {"_id": work_id})
    if work is None:
        raise HTTPException(404, "内容不存在")
    return work


def summary(fields):
    return {k: fields[k] for k in ("title", "summary", "cover", "artist", "tags", "voice_actors", "rj_code") if k in fields}


def describe(work):
    published = work.get("public")
    state = "draft"
    if published is not None:
        defaults = {"tags": [], "voice_actors": [], "rj_code": ""}
        draft = {**defaults, **work["draft"]}
        state = "published" if {**defaults, **published} == draft else "pending"
    return {"id": work["_id"], "visible": work.get("visible", True), "state": state}


def validate_file(ext, source):
    header = source.read(42)  # FLAC signature, metadata header and 34-byte STREAMINFO block
    source.seek(0)
    if ext == "flac" and (len(header) < 42 or header[:4] != b"fLaC" or
                          header[4] & 0x7f != 0 or header[5:8] != b"\x00\x00\x22"):
        raise HTTPException(422, "无法识别 FLAC 文件")
    if ext == "wav" and (header[:4] not in (b"RIFF", b"RF64") or header[8:12] != b"WAVE"):
        raise HTTPException(422, "无法识别 WAV 文件")
    if ext == "mp3" and not (header.startswith(b"ID3") or len(header) >= 4 and
                               header[0] == 255 and header[1] & 0xe0 == 0xe0):
        raise HTTPException(422, "无法识别 MP3 文件")
    if ext in ("lrc", "vtt"):
        try:
            subtitle = source.read().decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise HTTPException(422, "请将字幕保存为 UTF-8 编码") from exc
        source.seek(0)
        valid = (re.match(r"WEBVTT(?:[ \t\r\n]|$)", subtitle) if ext == "vtt"
                 else re.search(r"\[\d+:\d{2}(?:[.:]\d+)?\]", subtitle))
        if not valid:
            raise HTTPException(422, "字幕格式有误，请检查时间标记")


def provider_bucket(request, provider):
    bucket = request.app.state.audio_stores.get(provider)
    if bucket is None:
        raise HTTPException(503, "R2 存储尚未配置")
    return bucket


def bind_storage(request, library, work_id, entry, selected, *, existing):
    db = request.app.state.db
    provider = entry.get("provider", "rustfs")
    if not entry and not existing and selected == "r2":
        # An older editor may already have staged files in RustFS before the first save.
        if not db[f"{library}_assets"].find_one({"_id": {"$regex": f"^{work_id}/"}}, {"_id": 1}):
            provider = "r2"
    if selected is not None and selected != provider:
        raise HTTPException(409, "存储位置已选定，请保存草稿后迁移整个条目")
    if not entry and not existing:
        provider_bucket(request, provider)
        db.audio_storage.insert_one({"_id": f"{library}/{work_id}", "provider": provider})
    return provider


def check_storage_idle(entry):
    if storage_moving(entry):
        raise HTTPException(409, "文件正在迁移，请等待迁移完成")


def save_asset(request, library, work_id, ext, source, digest, size, revision, selected):
    db = request.app.state.db
    with audio_storage_lock(library, work_id):
        work = db[library].find_one({"_id": work_id}, {"deleting": 1, "revision": 1})
        if (work and work.get("deleting")) or (revision is not None and (work or {}).get("revision") != revision):
            raise HTTPException(409, "作品已更新或删除，请重新打开列表")
        entry = work_storage(db, library, work_id)
        check_storage_idle(entry)
        validate_file(ext, source)
        provider = bind_storage(request, library, work_id, entry, selected, existing=work is not None)
        return store_asset(request, library, work_id, ext, source, digest, size, provider)


def store_asset(request, library, work_id, ext, source, digest, size, provider):
    s3, bucket = provider_bucket(request, provider)
    directory = f"{library}/{work_id}"
    filename = f"{digest}.{ext}"
    if ext == "jpg":
        filename = store_novel_image(s3, directory, source.read(), bucket=bucket)
        size = s3.head_object(Bucket=bucket, Key=f"{directory}/{filename}")["ContentLength"]
    else:
        s3.upload_fileobj(source, bucket, f"{directory}/{filename}", ExtraArgs={"ContentType": TYPES[ext]}, Config=TRANSFER)
    request.app.state.db[f"{library}_assets"].update_one(
        {"_id": f"{work_id}/{filename}"},
        {"$setOnInsert": {"size": size}}, upsert=True)
    return {"file": filename}


def asset_response(library, work_id, filename, request, *, public):
    db = request.app.state.db
    if public and not db[library].find_one({**public_query(work_id), "public_files": filename}, {"_id": 1}):
        raise HTTPException(404, "文件不存在")
    asset = db[f"{library}_assets"].find_one({"_id": f"{work_id}/{filename}"})
    if asset is None:
        raise HTTPException(404, "文件不存在")
    provider = work_storage(db, library, work_id).get("provider", "rustfs")
    s3, bucket = provider_bucket(request, provider)
    ext = filename.rsplit(".", 1)[1]
    headers = {"Content-Type": TYPES[ext], "Cache-Control": "private, no-store",
               "X-Content-Type-Options": "nosniff", "Accept-Ranges": "bytes"}
    size = asset["size"]
    start, end, status = 0, size - 1, 200
    requested = request.headers.get("Range") if request.method == "GET" else None
    if requested:
        match = re.fullmatch(r"bytes=(\d{0,18})-(\d{0,18})", requested)
        if not match or not any(match.groups()):
            return Response(status_code=416, headers={**headers, "Content-Range": f"bytes */{size}"})
        first, last = match.groups()
        start = int(first) if first else max(0, size - int(last))
        if first and last:
            end = min(end, int(last))
        if start > end:
            return Response(status_code=416, headers={**headers, "Content-Range": f"bytes */{size}"})
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        status = 206
    headers["Content-Length"] = str(end - start + 1)
    if request.method == "HEAD":
        return Response(headers=headers)
    options = {"Range": f"bytes={start}-{end}"} if status == 206 else {}
    try:
        obj = s3.get_object(Bucket=bucket, Key=f"{library}/{work_id}/{filename}", **options)
    except ClientError as exc:
        if exc.response["ResponseMetadata"]["HTTPStatusCode"] == 404:
            raise HTTPException(404, "文件不存在") from exc
        raise HTTPException(503, "文件暂时无法读取") from exc
    except BotoCoreError as exc:
        raise HTTPException(503, "文件暂时无法读取") from exc

    def chunks():
        stream = obj["Body"]
        try:
            yield from stream.iter_chunks(128 * 1024)
        finally:
            stream.close()

    return StreamingResponse(chunks(), status_code=status, headers=headers)


def audio_routers(library, label, edit_model):
    defaults = {"tags": [], **({"voice_actors": [], "rj_code": ""} if library == "asmr" else {})}
    caption = "歌词" if library == "music" else "字幕"
    publish_permission = f"{library}.publish"
    router = APIRouter(prefix=f"/{library}", tags=[label], dependencies=[Depends(require(f"{library}.view"))])
    admin = APIRouter(prefix=f"/admin/{library}", tags=[f"{label}管理"],
                      dependencies=[Depends(browser_request), Depends(require(f"{library}.edit"))])

    @router.get("")
    def catalog(request: Request):
        return [{"id": work["_id"], **defaults, **summary(work["public"])} for work in request.app.state.db[library].find(
            {"public": {"$exists": True}, **VISIBLE},
            {"public.title": 1, "public.summary": 1, "public.cover": 1, "public.tags": 1,
             "public.artist": 1, "public.voice_actors": 1, "public.rj_code": 1}).sort([("created", -1), ("_id", 1)])]

    @router.get("/{work_id}")
    def detail(work_id: RouteId, request: Request):
        work = get_work(request.app.state.db[library], work_id, public=True)
        return {"id": work_id, **defaults, **work["public"]}

    @admin.get("")
    def list_works(request: Request):
        return [{**describe(work), "title": work["draft"]["title"], "revision": work["revision"],
                 "deleting": work.get("deleting", False),
                 **({"voice_actors": work["draft"].get("voice_actors", []), "rj_code": work["draft"].get("rj_code", "")}
                    if library == "asmr" else {})} for work in
                request.app.state.db[library].find().sort([("created", -1), ("_id", 1)])]

    @admin.get("/storage-options")
    def storage_options(request: Request):
        return {"providers": list(request.app.state.audio_stores)}

    @admin.get("/{work_id}/storage")
    def read_storage(work_id: RouteId, request: Request):
        db = request.app.state.db
        get_work(db[library], work_id)
        return storage_status(work_storage(db, library, work_id))

    @admin.post("/{work_id}/storage", status_code=202)
    def move_storage(work_id: RouteId, body: StorageEdit, request: Request):
        db = request.app.state.db
        target = body.storage
        try:
            with audio_storage_lock(library, work_id, wait=False):
                work = get_work(db[library], work_id)
                if work.get("deleting"):
                    raise HTTPException(409, "条目正在删除")
                entry = work_storage(db, library, work_id)
                provider = entry.get("provider", "rustfs")
                check_storage_idle(entry)
                if provider == target:
                    return storage_status(entry)
                provider_bucket(request, provider)
                provider_bucket(request, target)
                migration = {"target": target, "state": "queued", "copied": 0}
                db.audio_storage.update_one({"_id": f"{library}/{work_id}"}, {"$set": {
                    "provider": provider, "migration": migration,
                }, "$unset": {"cleanup": ""}}, upsert=True)
        except BlockingIOError as exc:
            raise HTTPException(409, "正在处理文件，请稍后重试") from exc
        return storage_status({"provider": provider, "migration": migration})

    @admin.get("/{work_id}")
    def edit_work(work_id: RouteId, request: Request):
        work = get_work(request.app.state.db[library], work_id)
        if work.get("deleting"):
            raise HTTPException(409, "作品正在删除，请从列表重试删除")
        return {**describe(work), **defaults, **work["draft"], "revision": work["revision"],
                **storage_status(work_storage(request.app.state.db, library, work_id))}

    @admin.put("/{work_id}")
    def save_work(work_id: RouteId, body: edit_model, request: Request, user=Depends(session_identity)):
        publish = body.action == "publish"
        if publish and publish_permission not in user["permissions"]:
            raise HTTPException(403, f"当前角色没有发布{label}权限")
        tracks = [track for folder in body.folders for track in folder.tracks]
        if publish and not tracks:
            raise HTTPException(422, "发布前请至少上传一条音轨")
        if publish and any(folder.pending for folder in body.folders):
            raise HTTPException(422, f"请先配对或移除尚未分配的{caption}")
        images = [p.file for p in body.gallery] + ([body.cover] if body.cover else [])
        subtitles = [sub.file for track in tracks for sub in track.subtitles]
        pending = [sub.file for folder in body.folders for sub in folder.pending]
        groups = [(images, {"jpg"}), ([t.file for t in tracks], AUDIO), (subtitles + pending, {"lrc", "vtt"})]
        if any(file.rsplit(".", 1)[1] not in formats for files, formats in groups for file in files):
            raise HTTPException(422, "有文件被放到了错误的位置")
        db = request.app.state.db
        files = set(images + subtitles + [t.file for t in tracks])
        expected = files | set(pending)
        existing = db[f"{library}_assets"].count_documents({"_id": {"$in": [f"{work_id}/{file}" for file in expected]}})
        if existing != len(expected):
            raise HTTPException(422, "有文件尚未上传或不属于这部作品")
        old = get_work(db[library], work_id) if body.revision is not None else {"_id": work_id}
        data = body.model_dump(exclude={"revision", "action", "storage"})
        if body.revision is not None:
            for field in defaults.keys() - body.model_fields_set:
                data[field] = old["draft"].get(field, defaults[field])
        fields = {"draft": data}
        if body.revision is None:
            fields["created"] = datetime.now(timezone.utc)
        if publish:
            fields.update(public=data, public_files=sorted(files))
        key = {"_id": work_id}
        if body.revision is not None:
            key["deleting"] = {"$ne": True}
        if body.revision is None:
            with audio_storage_lock(library, work_id):
                if db[library].find_one(key, {"_id": 1}):
                    raise HTTPException(409, "版本已更新，请保留本次编辑并重新打开")
                bind_storage(request, library, work_id, work_storage(db, library, work_id), body.storage, existing=False)
                revision = write_revision(db[library], key, body.revision, fields)
        else:
            revision = write_revision(db[library], key, body.revision, fields)
        return {**describe({**old, **fields}), **data, "revision": revision,
                **storage_status(work_storage(db, library, work_id))}

    @admin.put("/{work_id}/visibility", dependencies=[Depends(require(publish_permission))])
    def change_visibility(work_id: RouteId, body: Visibility, request: Request):
        return set_visibility(request.app.state.db[library], {"_id": work_id, "deleting": {"$ne": True}}, body)

    @admin.delete("/{work_id}", status_code=204)
    def delete_work(work_id: RouteId, revision: Annotated[int, Query(ge=1)], request: Request,
                    user=Depends(session_identity)):
        db = request.app.state.db
        check_storage_idle(work_storage(db, library, work_id))
        with audio_storage_lock(library, work_id):
            work = db[library].find_one({"_id": work_id}, {"revision": 1, "public.title": 1})
            if work is None:
                return Response(status_code=204)
            if "public" in work and publish_permission not in user["permissions"]:
                raise HTTPException(403, f"删除已发布内容需要{label}发布权限")
            if revision != work["revision"]:
                raise HTTPException(409, "作品版本已更新，请刷新列表后重新确认删除")
            entry = work_storage(db, library, work_id)
            check_storage_idle(entry)
            providers = {entry.get("provider", "rustfs")}
            if "migration" in entry:
                providers.add(entry["migration"]["target"])
            if "cleanup" in entry:
                providers.add(entry["cleanup"]["provider"])
            buckets = {provider: provider_bucket(request, provider) for provider in providers}
            key = {"_id": work_id, "revision": revision}
            try:
                claimed = db[library].update_one(key, {"$set": {"deleting": True, "visible": False}})
                if not claimed.matched_count:
                    raise HTTPException(409, "作品版本已更新，请刷新列表后重新确认删除")
                for provider, (s3, bucket) in buckets.items():
                    purge_audio_files(s3, bucket, f"{library}/{work_id}/", check_versioning=provider == "rustfs")
                db[f"{library}_assets"].delete_many({"_id": {"$regex": f"^{work_id}/"}})
                db.audio_storage.delete_one({"_id": f"{library}/{work_id}"})
                db[library].delete_one(key)
            except (ClientError, BotoCoreError, PyMongoError) as exc:
                raise HTTPException(503, "删除未完成，请重试删除以继续清理文件和记录") from exc
        return Response(status_code=204)

    @admin.post("/{work_id}/files/{ext}")
    async def upload(work_id: RouteId, ext: Literal["mp3", "wav", "flac", "lrc", "vtt", "jpg"], request: Request,
                     revision: Annotated[int | None, Query(ge=1)] = None,
                     storage: StorageProvider | None = None):
        db = request.app.state.db
        check_storage_idle(await run_in_threadpool(work_storage, db, library, work_id))
        if revision is None:
            # Older editors upload without a revision, including before the first draft save.
            current = await run_in_threadpool(db[library].find_one, {"_id": work_id}, {"revision": 1})
            revision = current["revision"] if current else None
        limit = getattr(settings(), f"{library}_max_audio_mb") * 1024 * 1024 if ext in AUDIO else 1024 * 1024
        checksum = sha256()
        size = 0
        try:
            with TemporaryFile() as source:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > limit:
                        raise HTTPException(413, f"文件不能超过 {limit // (1024 * 1024)} MB")
                    checksum.update(chunk)
                    await run_in_threadpool(source.write, chunk)
                if not size:
                    raise HTTPException(422, "文件为空")
                source.seek(0)
                return await run_in_threadpool(save_asset, request, library, work_id, ext, source,
                                               checksum.hexdigest(), size, revision, storage)
        except (BotoCoreError, ClientError, S3UploadFailedError, OSError) as exc:
            raise HTTPException(503, "文件暂时无法保存，请重试") from exc

    @router.get("/{work_id}/files/{filename}")
    @router.head("/{work_id}/files/{filename}")
    def read_file(work_id: RouteId, filename: AssetPath, request: Request):
        return asset_response(library, work_id, filename, request, public=True)

    @admin.get("/{work_id}/files/{filename}")
    @admin.head("/{work_id}/files/{filename}")
    def preview_file(work_id: RouteId, filename: AssetPath, request: Request):
        return asset_response(library, work_id, filename, request, public=False)

    return router, admin
