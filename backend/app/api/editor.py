from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Request
from pydantic import BaseModel, Field, StrictBool, StringConstraints
from pymongo.errors import DuplicateKeyError

from app.api.auth import browser_request, require, session_identity
from app.api.visibility import Visibility, set_visibility
from app.services.roles import EDIT, PUBLISH

router = APIRouter(prefix="/admin/articles", tags=["文章管理"],
                   dependencies=[Depends(browser_request), Depends(require(EDIT))])
Slug = Annotated[str, Path(min_length=1, max_length=256)]


class Edit(BaseModel):
    initial_visible: StrictBool = Field(default=True, exclude=True)
    revision: int | None = Field(ge=0)
    action: Literal["draft", "publish"]
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    summary: str = Field(max_length=500)
    cover: str = Field(pattern=r"^/api/v1/media/[a-zA-Z0-9_-]{1,120}\.jpg$")
    paragraphs: list[Annotated[str, StringConstraints(max_length=50000)]] = Field(max_length=1000)


def describe(article):
    content = article.get("draft", article)
    state = "draft"
    if article.get("published", True):
        state = "pending" if "draft" in article else "published"
    return {
        "slug": article["slug"], "title": content["title"], "category": content["category"],
        "state": state, "visible": article.get("visible", True),
        "updated": article.get("updated", article.get("date")), "revision": article.get("revision", 0),
    }


@router.get("")
def list_edits(request: Request):
    articles = request.app.state.db.articles.find({}, {"paragraphs": 0, "draft.paragraphs": 0})
    return sorted(map(describe, articles), key=lambda a: a["updated"], reverse=True)


@router.get("/{slug}")
def get_edit(slug: Slug, request: Request):
    article = request.app.state.db.articles.find_one({"slug": slug})
    if article is None:
        raise HTTPException(404, "文章不存在")
    content = article.get("draft", article)
    return {**describe(article), **{k: content[k] for k in ("summary", "cover", "paragraphs")}}


@router.put("/{slug}")
def save(slug: Slug, body: Edit, request: Request, user=Depends(session_identity)):
    if (body.action == "publish" or (body.revision is None and not body.initial_visible)) and PUBLISH not in user["permissions"]:
        raise HTTPException(403, "当前角色没有发布权限")
    articles = request.app.state.db.articles
    now = datetime.now(timezone.utc)
    content = body.model_dump(exclude={"action", "revision"})
    content["paragraphs"] = [p.strip() for p in body.paragraphs if p.strip()]
    publishing = body.action == "publish"
    if publishing and not content["paragraphs"]:
        raise HTTPException(422, "发布前请填写正文")
    current = articles.find_one({"slug": slug}, {"revision": 1, "date": 1})
    conflict = HTTPException(409, "文章版本已更新，请保留本次文字并重新打开文章")
    stored_revision = current.get("revision", 0) if current else None
    if body.revision != stored_revision:
        raise conflict
    fields = {"revision": (body.revision or 0) + 1, "updated": now.isoformat()}
    if publishing:
        fields.update(content, published=True, date=(current or {}).get("date", now.date().isoformat()))
    else:
        fields["draft"] = content
    if current is None:
        try:
            articles.insert_one({"slug": slug, "published": publishing, "visible": body.initial_visible, **fields})
        except DuplicateKeyError as exc:
            raise conflict from exc
    else:
        update = {"$set": fields}
        if publishing:
            update["$unset"] = {"draft": ""}
        result = articles.update_one({"_id": current["_id"], "revision": current.get("revision")}, update)
        if not result.matched_count:
            raise conflict
    return {"slug": slug, "revision": fields["revision"]}


@router.put("/{slug}/visibility", dependencies=[Depends(require(PUBLISH))])
def change_visibility(slug: Slug, body: Visibility, request: Request):
    return set_visibility(request.app.state.db.articles, {"slug": slug}, body)
