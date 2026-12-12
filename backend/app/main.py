from contextlib import asynccontextmanager
from threading import Event, Thread

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pymongo.errors import PyMongoError

from app.api import access, articles, asmr, auth, comments, editor, media, music, novels
from app.config import settings
from app.services.audio_migration import run_audio_migrations
from app.services.resources import audio_stores, resources


@asynccontextmanager
async def lifespan(app: FastAPI):
    with resources() as (db, s3):
        app.state.db, app.state.s3 = db, s3
        with audio_stores(s3) as stores:
            app.state.audio_stores = stores
            stopping = Event()
            worker = Thread(target=run_audio_migrations, args=(db, stores, stopping), daemon=True)
            worker.start()
            try:
                yield
            finally:
                stopping.set()
                await run_in_threadpool(worker.join)


app = FastAPI(title="海风手记 API", version="0.1.0", lifespan=lifespan,
              docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
for router in (articles.router, media.router, media.admin, auth.router, editor.router,
               access.router, comments.public, comments.admin, novels.router, novels.admin, asmr.router, asmr.admin,
               music.router, music.admin):
    app.include_router(router, prefix="/api/v1")


@app.middleware("http")
async def cache_control(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith(("/api/v1/admin/", "/api/v1/auth/", "/api/v1/novels", "/api/v1/asmr", "/api/v1/music", "/api/v1/articles")):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/health", tags=["运维"])
def health(request: Request):
    try:
        request.app.state.db.command("ping")
        request.app.state.s3.head_bucket(Bucket=settings().s3_bucket)
    except (PyMongoError, BotoCoreError, ClientError) as exc:
        raise HTTPException(503, "存储服务尚未就绪") from exc
    return {"status": "ok"}
