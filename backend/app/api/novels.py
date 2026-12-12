from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from typing import Annotated, Literal

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, HTTPException, Path, Request
from fastapi.concurrency import run_in_threadpool
from PIL import Image, ImageOps
from pydantic import BaseModel, Field, StrictBool, StringConstraints, field_validator
from pymongo.errors import DuplicateKeyError

from app.api.auth import browser_request, require, session_identity
from app.api.media import stream_image
from app.api.visibility import VISIBLE, Visibility, set_visibility
from app.config import settings
from app.services.roles import EDIT_NOVELS, PUBLISH_NOVELS, VIEW_NOVELS

router = APIRouter(prefix="/novels", tags=["小说"], dependencies=[Depends(require(VIEW_NOVELS))])
admin = APIRouter(prefix="/admin/novels", tags=["小说管理"],
                  dependencies=[Depends(browser_request), Depends(require(EDIT_NOVELS))])
Id = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{24}$")]
RouteId = Annotated[Id, Path()]
ImageFile = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}\.jpg$")]
ImageName = Annotated[ImageFile, Path()]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Tag = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
MAX_IMAGE_BYTES = 1024 * 1024


class Revision(BaseModel):
    revision: int | None = Field(ge=0)
    action: Literal["draft", "publish"]


class Labeled(Revision):
    title: Title
    tags: list[Tag] = Field(max_length=24)

    @field_validator("tags")
    @classmethod
    def unique_tags(cls, values):
        return list(dict.fromkeys(values))


class BookEdit(Labeled):
    initial_visible: StrictBool = Field(default=True, exclude=True)
    summary: str = Field(max_length=1000)
    cover: ImageFile | None = None


class Mark(BaseModel):
    type: Literal["bold", "italic", "underline", "strike"]


class Text(BaseModel):
    type: Literal["text"]
    text: str = Field(min_length=1, max_length=300_000)
    marks: list[Mark] = Field(default_factory=list, max_length=4)


class LineBreak(BaseModel):
    type: Literal["hardBreak"]


Inline = Annotated[Text | LineBreak, Field(discriminator="type")]


class Paragraph(BaseModel):
    type: Literal["paragraph"]
    content: list[Inline] = Field(default_factory=list, max_length=5000)


class HeadingAttrs(BaseModel):
    level: Literal[2, 3]


class Heading(Paragraph):
    type: Literal["heading"]
    attrs: HeadingAttrs


class PageBreak(BaseModel):
    type: Literal["pageBreak"]


class ImageAttrs(BaseModel):
    src: Annotated[str, StringConstraints(pattern=r"^/api/v1/admin/novels/[0-9a-f]{24}/chapters/[0-9a-f]{24}/images/[0-9a-f]{64}\.jpg$")]
    alt: str | None = Field(default=None, max_length=300)


class Illustration(BaseModel):
    type: Literal["image"]
    attrs: ImageAttrs


Block = Annotated[Paragraph | Heading | PageBreak | Illustration, Field(discriminator="type")]


class ChapterEdit(Labeled):
    content: list[Block] = Field(max_length=5000)


class Order(BaseModel):
    revision: int = Field(ge=1)
    chapters: list[Id] = Field(max_length=5000)


PUBLIC_BOOK = {"public": {"$exists": True}, **VISIBLE}


def find_book(db, book_id, *, published=False):
    query = PUBLIC_BOOK if published else {}
    book = db.novels.find_one({"_id": book_id, **query})
    if book is None:
        raise HTTPException(404, "小说不存在")
    return book


def image_path(book_id, chapter_id, filename=""):
    return f"/api/v1/admin/novels/{book_id}/chapters/{chapter_id}/images/{filename}"


def image_key(book_id, chapter_id, filename):
    return f"novels/{book_id}/{chapter_id}/{filename}"


def catalog(book):
    return {"id": book["_id"], **book["public"]}


def chapter_list(db, book, *, published):
    query = {"book": book["_id"]}
    if published:
        query["public"] = {"$exists": True}
    chapters = db.novel_chapters.find(query, {"draft.content": 0, "public.content": 0}).sort(
        [("created", 1), ("_id", 1)])
    by_id = {chapter["_id"]: chapter for chapter in chapters}
    ordered = [by_id.pop(item) for item in book.get("order", []) if item in by_id]
    return [*ordered, *by_id.values()]


def chapter_info(chapter, *, published):
    fields = chapter["public"] if published else chapter.get("draft", chapter.get("public"))
    info = {"id": chapter["_id"], **fields}
    if not published:
        info["state"] = ("pending" if "draft" in chapter else "published") if "public" in chapter else "draft"
        info["revision"] = chapter["revision"]
    return info


def write_revision(collection, key, revision, fields, *, clear_draft=False):
    conflict = HTTPException(409, "版本已更新，请保留本次编辑并重新打开")
    next_revision = (revision or 0) + 1
    fields["revision"] = next_revision
    if revision is None:
        try:
            collection.insert_one({**key, **fields})
        except DuplicateKeyError as exc:
            raise conflict from exc
    else:
        update = {"$set": fields}
        if clear_draft:
            update["$unset"] = {"draft": ""}
        if not collection.update_one({**key, "revision": revision}, update).matched_count:
            raise conflict
    return next_revision


def check_publish(action, user):
    if action == "publish" and PUBLISH_NOVELS not in user["permissions"]:
        raise HTTPException(403, "当前角色没有发布小说权限")


@router.get("")
def novel_page(request: Request):
    db = request.app.state.db
    visible = db.novel_chapters.distinct("book", {"public": {"$exists": True}})
    books = db.novels.find({"_id": {"$in": visible}, **PUBLIC_BOOK},
                          {"public.title": 1, "public.summary": 1, "public.tags": 1}).sort([("created", -1), ("_id", 1)])
    return {"title": "小说", "novels": [catalog(book) for book in books]}


@router.get("/{book_id}")
def read_book(book_id: RouteId, request: Request):
    db = request.app.state.db
    book = find_book(db, book_id, published=True)
    chapters = chapter_list(db, book, published=True)
    if not chapters:
        raise HTTPException(404, "小说尚未发布")
    return {**catalog(book), "chapters": [chapter_info(c, published=True) for c in chapters]}


@router.get("/{book_id}/chapters/{chapter_id}")
def read_chapter(book_id: RouteId, chapter_id: RouteId, request: Request):
    db = request.app.state.db
    find_book(db, book_id, published=True)
    chapter = db.novel_chapters.find_one(
        {"_id": chapter_id, "book": book_id, "public": {"$exists": True}}, {"draft": 0})
    if chapter is None:
        raise HTTPException(404, "章节不存在或尚未发布")
    info = chapter_info(chapter, published=True)
    for block in info["content"]:
        if block["type"] == "image":
            src = block["attrs"]["src"]
            block["attrs"]["src"] = src.replace("/admin/novels/", "/novels/", 1)
    return info


def book_state(info, published):
    if published is None:
        return "draft"
    # Older metadata may omit the optional cover instead of storing null.
    return "published" if {"cover": None, **info} == {"cover": None, **published} else "pending"


def admin_book(book):
    return {"id": book["_id"], **book["info"], "visible": book.get("visible", True),
            "state": book_state(book["info"], book.get("public"))}


@admin.get("")
def list_books(request: Request):
    books = request.app.state.db.novels.find().sort([("created", -1), ("_id", 1)])
    return [admin_book(book) for book in books]


@admin.get("/{book_id}")
def edit_book(book_id: RouteId, request: Request):
    db = request.app.state.db
    book = find_book(db, book_id)
    chapters = chapter_list(db, book, published=False)
    return {**admin_book(book), "revision": book["revision"],
            "chapters": [chapter_info(c, published=False) for c in chapters]}


@admin.put("/{book_id}")
def save_book(book_id: RouteId, body: BookEdit, request: Request, user=Depends(session_identity)):
    if body.revision is None and not body.initial_visible and PUBLISH_NOVELS not in user["permissions"]:
        raise HTTPException(403, "当前角色没有设置小说显示状态的权限")
    check_publish(body.action, user)
    info = body.model_dump(exclude={"action", "revision"})
    db = request.app.state.db
    previous = find_book(db, book_id) if body.revision is not None else {}
    if "cover" not in body.model_fields_set and previous:
        info["cover"] = previous["info"].get("cover")
    if info["cover"]:
        try:
            request.app.state.s3.head_object(Bucket=settings().s3_bucket,
                                             Key=f"novels/{book_id}/covers/{info['cover']}")
        except ClientError as exc:
            if exc.response["ResponseMetadata"]["HTTPStatusCode"] == 404:
                raise HTTPException(422, "封面不存在，请重新选择图片") from exc
            raise HTTPException(503, "暂时无法读取封面，请稍后重试") from exc
        except BotoCoreError as exc:
            raise HTTPException(503, "暂时无法读取封面，请稍后重试") from exc
    fields = {"info": info}
    if body.revision is None:
        fields["visible"] = body.initial_visible
        fields["created"] = datetime.now(timezone.utc)
    if body.action == "publish":
        fields["public"] = info
    revision = write_revision(request.app.state.db.novels, {"_id": book_id}, body.revision, fields)
    return {"revision": revision, **info, "state": book_state(info, fields.get("public", previous.get("public")))}


@admin.put("/{book_id}/visibility", dependencies=[Depends(require(PUBLISH_NOVELS))])
def change_visibility(book_id: RouteId, body: Visibility, request: Request):
    return set_visibility(request.app.state.db.novels, {"_id": book_id}, body)


@admin.put("/{book_id}/order")
def reorder(book_id: RouteId, body: Order, request: Request):
    db = request.app.state.db
    find_book(db, book_id)
    current = set(db.novel_chapters.distinct("_id", {"book": book_id}))
    if len(body.chapters) != len(current) or set(body.chapters) != current:
        raise HTTPException(409, "章节列表已变化，请重新打开小说")
    return {"revision": write_revision(db.novels, {"_id": book_id}, body.revision,
                                       {"order": body.chapters})}


@admin.get("/{book_id}/chapters/{chapter_id}")
def edit_chapter(book_id: RouteId, chapter_id: RouteId, request: Request):
    chapter = request.app.state.db.novel_chapters.find_one({"_id": chapter_id, "book": book_id})
    if chapter is None:
        raise HTTPException(404, "章节不存在")
    return chapter_info(chapter, published=False)


@admin.put("/{book_id}/chapters/{chapter_id}")
def save_chapter(book_id: RouteId, chapter_id: RouteId, body: ChapterEdit, request: Request,
                 user=Depends(session_identity)):
    check_publish(body.action, user)
    db = request.app.state.db
    book = find_book(db, book_id)
    publishing = body.action == "publish"
    content = body.model_dump(exclude={"action", "revision"})
    prefix = image_path(book_id, chapter_id)
    if any(isinstance(block, Illustration) and not block.attrs.src.startswith(prefix)
           for block in body.content):
        raise HTTPException(422, "请在当前章节内上传插图")
    if publishing and not any(
        isinstance(block, Illustration) or (
            isinstance(block, Paragraph) and any(isinstance(node, Text) and node.text.strip()
                                                 for node in block.content))
        for block in body.content
    ):
        raise HTTPException(422, "发布前请填写章节正文")
    fields = {"public" if publishing else "draft": content}
    if body.revision is None:
        fields["created"] = datetime.now(timezone.utc)
    if publishing and "public" not in book:
        db.novels.update_one({"_id": book_id, "public": {"$exists": False}},
                             [{"$set": {"public": "$info"}}])
    revision = write_revision(db.novel_chapters, {"_id": chapter_id, "book": book_id},
                              body.revision, fields, clear_draft=publishing)
    return {"revision": revision}


def store_novel_image(s3, directory, data, *, bucket=None):
    try:
        with Image.open(BytesIO(data), formats=("JPEG",)) as image:
            if max(image.size) > 2000:
                raise HTTPException(422, "请缩小图片后重新上传")
            output = BytesIO()
            ImageOps.exif_transpose(image).convert("RGB").save(output, "JPEG", quality=92)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "无法读取图片") from exc
    content = output.getvalue()
    filename = f"{sha256(content).hexdigest()}.jpg"
    try:
        s3.put_object(Bucket=bucket if bucket is not None else settings().s3_bucket, Key=f"{directory}/{filename}",
                      Body=content, ContentType="image/jpeg")
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(503, "图片暂时无法保存，请稍后重试") from exc
    return filename


async def receive_image(request: Request, directory: str):
    if request.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "image/jpeg":
        raise HTTPException(415, "请上传 JPEG 图片")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_IMAGE_BYTES:
            raise HTTPException(413, "处理后的图片不能超过 1 MB")
        data.extend(chunk)
    return await run_in_threadpool(store_novel_image, request.app.state.s3, directory, data)


@admin.post("/{book_id}/chapters/{chapter_id}/images")
async def upload_image(book_id: RouteId, chapter_id: RouteId, request: Request):
    await run_in_threadpool(find_book, request.app.state.db, book_id)
    filename = await receive_image(request, f"novels/{book_id}/{chapter_id}")
    return {"src": image_path(book_id, chapter_id, filename)}


@admin.post("/{book_id}/covers")
async def upload_cover(book_id: RouteId, request: Request):
    filename = await receive_image(request, f"novels/{book_id}/covers")
    return {"cover": filename}


@admin.get("/{book_id}/covers/{filename}")
def edit_cover(book_id: RouteId, filename: ImageName, request: Request):
    return stream_image(request.app.state.s3, f"novels/{book_id}/covers/{filename}")


@router.get("/{book_id}/covers/{filename}")
def read_cover(book_id: RouteId, filename: ImageName, request: Request):
    db = request.app.state.db
    if (not db.novels.find_one({"_id": book_id, "public.cover": filename, **VISIBLE}, {"_id": 1})
            or not db.novel_chapters.find_one({"book": book_id, "public": {"$exists": True}}, {"_id": 1})):
        raise HTTPException(404, "封面不存在")
    return stream_image(request.app.state.s3, f"novels/{book_id}/covers/{filename}")


@admin.get("/{book_id}/chapters/{chapter_id}/images/{filename}")
def edit_illustration(book_id: RouteId, chapter_id: RouteId, filename: ImageName, request: Request):
    return stream_image(request.app.state.s3, image_key(book_id, chapter_id, filename))


@router.get("/{book_id}/chapters/{chapter_id}/images/{filename}")
def read_illustration(book_id: RouteId, chapter_id: RouteId, filename: ImageName, request: Request):
    db = request.app.state.db
    find_book(db, book_id, published=True)
    if not db.novel_chapters.find_one(
        {"_id": chapter_id, "book": book_id,
         "public.content.attrs.src": image_path(book_id, chapter_id, filename)}, {"_id": 1}
    ):
        raise HTTPException(404, "插图不存在")
    return stream_image(request.app.state.s3, image_key(book_id, chapter_id, filename))
