from typing import Annotated, Literal

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from app.api.articles import PUBLIC, PUBLISHED
from app.api.auth import browser_request, require, session_identity
from app.services.roles import MODERATE

public = APIRouter(prefix="/articles", tags=["文章评论"], dependencies=[Depends(browser_request)])
admin = APIRouter(prefix="/admin/comments", tags=["评论审核"],
                  dependencies=[Depends(browser_request), Depends(require(MODERATE))])
Status = Literal["pending", "approved", "rejected"]
PAGE_SIZE = 20


class Submission(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Review(BaseModel):
    previous: Status
    status: Literal["approved", "rejected"]


def article_or_404(db, slug):
    if not db.articles.find_one({"slug": slug, **PUBLIC}, {"_id": 1}):
        raise HTTPException(404, "手记不存在")


def object_id(value):
    if not ObjectId.is_valid(value):
        raise HTTPException(422, "无效的评论编号")
    return ObjectId(value)


def page(db, query, before, moderation=False):
    if before:
        query["_id"] = {"$lt": object_id(before)}
    rows = list(db.comments.find(query).sort("_id", -1).limit(PAGE_SIZE + 1))
    items = []
    for row in rows[:PAGE_SIZE]:
        item = {k: row[k] for k in ("nickname", "text")}
        item.update(id=str(row["_id"]), created=row["_id"].generation_time)
        if moderation:
            item.update(status=row["status"], slug=row["slug"], author=row.get("author"))
        items.append(item)
    return {"items": items, "next": items[-1]["id"] if len(rows) > PAGE_SIZE else None}


@public.get("/{slug}/comments")
def list_comments(slug: str, request: Request, before: str | None = None):
    db = request.app.state.db
    article_or_404(db, slug)
    return page(db, {"slug": slug, "status": "approved"}, before)


@public.post("/{slug}/comments", status_code=201)
def submit(slug: str, body: Submission, request: Request, user=Depends(session_identity)):
    db = request.app.state.db
    article_or_404(db, slug)
    db.comments.insert_one({"slug": slug, "author": user["username"], "nickname": user["nickname"],
                            "text": body.text, "status": "pending"})
    return {"status": "pending"}


@admin.get("")
def queue(request: Request, status: Status = "pending", before: str | None = None):
    db = request.app.state.db
    result = page(db, {"status": status}, before, moderation=True)
    slugs = {item["slug"] for item in result["items"]}
    titles = {a["slug"]: a["title"] for a in db.articles.find(
        {"slug": {"$in": list(slugs)}, **PUBLISHED}, {"slug": 1, "title": 1})}
    for item in result["items"]:
        item["title"] = titles.get(item["slug"], item["slug"])
    return result


@admin.patch("/{comment_id}")
def review(comment_id: str, body: Review, request: Request):
    result = request.app.state.db.comments.update_one(
        {"_id": object_id(comment_id), "status": body.previous}, {"$set": {"status": body.status}})
    if not result.matched_count:
        raise HTTPException(409, "评论状态已变化，请刷新列表")
    return {"ok": True}
