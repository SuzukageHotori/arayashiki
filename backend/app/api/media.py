from hashlib import sha256
from io import BytesIO

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from PIL import Image

from app.api.auth import browser_request, require
from app.config import settings
from app.services.journal_covers import journal_cover_key
from app.services.roles import EDIT

router = APIRouter(prefix="/media", tags=["图片"])
admin = APIRouter(prefix="/admin/media", tags=["图片管理"],
                  dependencies=[Depends(browser_request), Depends(require(EDIT))])
COVER_SIZE = (1176, 784)
# Accept uploads from an editor opened before the crop ratio changed.
LEGACY_COVER_SIZE = (1176, 600)
MAX_COVER_BYTES = 1024 * 1024


@admin.post("/covers")
async def upload_cover(request: Request):
    if request.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "image/jpeg":
        raise HTTPException(415, "请上传裁切后的 JPEG 封面")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_COVER_BYTES:
            raise HTTPException(413, "裁切后的封面不能超过 1 MB")
        data.extend(chunk)
    return await run_in_threadpool(store_cover, request.app.state.s3, data)


def store_cover(s3, data: bytearray):
    try:
        with Image.open(BytesIO(data), formats=("JPEG",)) as image:
            if image.size not in (COVER_SIZE, LEGACY_COVER_SIZE):
                raise HTTPException(422, "请按封面比例裁切后再上传")
            output = BytesIO()
            image.convert("RGB").save(output, format="JPEG", quality=95)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "无法读取封面图片") from exc

    content = output.getvalue()
    filename = f"upload-{sha256(content).hexdigest()}.jpg"
    try:
        s3.put_object(Bucket=settings().s3_bucket, Key=journal_cover_key(filename),
                      Body=content, ContentType="image/jpeg")
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(503, "封面暂时无法保存，请稍后重试") from exc
    return {"cover": f"/api/v1/media/{filename}"}


@router.get("/{filename}")
def read_image(filename: str, request: Request):
    if not filename.endswith(".jpg"):
        raise HTTPException(404)
    return stream_image(request.app.state.s3, journal_cover_key(filename), cache="public, max-age=3600")


def stream_image(s3, key, *, cache="private, no-store"):
    try:
        obj = s3.get_object(Bucket=settings().s3_bucket, Key=key)
    except ClientError as exc:
        if exc.response["Error"]["Code"] in {"NoSuchKey", "404"}:
            raise HTTPException(404, "图片不存在") from exc
        raise

    def chunks():
        stream = obj["Body"]
        try:
            yield from stream.iter_chunks(64 * 1024)
        finally:
            stream.close()

    return StreamingResponse(chunks(), media_type="image/jpeg",
                             headers={"Cache-Control": cache})
