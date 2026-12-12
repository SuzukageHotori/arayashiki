from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from datetime import date

from app.api.visibility import VISIBLE

router = APIRouter(prefix="/articles", tags=["手记"])


class ArticleSummary(BaseModel):
    slug: str
    title: str
    category: str
    summary: str
    date: date
    cover: str


class Article(ArticleSummary):
    paragraphs: list[str]


# Original seeded articles predate the publication flag.
PUBLISHED = {"$or": [{"published": True}, {"published": {"$exists": False}}]}
PUBLIC = {**PUBLISHED, **VISIBLE}


@router.get("", response_model=list[ArticleSummary])
def list_articles(request: Request):
    return list(request.app.state.db.articles.find(PUBLIC, {"_id": 0, "paragraphs": 0, "draft": 0}).sort(
        [("date", -1), ("slug", 1)]
    ))


@router.get("/{slug}", response_model=Article)
def read_article(slug: str, request: Request):
    article = request.app.state.db.articles.find_one({"slug": slug, **PUBLIC}, {"draft": 0})
    if article is None:
        raise HTTPException(404, "手记不存在")
    return article
