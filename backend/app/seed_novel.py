"""Insert the published Sumida River reading fixture without replacing edits."""

import re
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from app.api.novels import BookEdit, ChapterEdit
from app.services.resources import resources

DATA = Path(__file__).resolve().parents[1] / "data" / "novels"
FIXTURE = "sumida-next-train"
CHAPTERS = (
    ("sumida-1", "第一章｜借来的一盏灯", ["清澄白河", "相识"]),
    ("sumida-2", "第二章｜把日子写进日历", ["札幌", "异地"]),
)


def fixture_id(key):
    return sha256(f"arayashiki:{FIXTURE}:{key}".encode()).hexdigest()[:24]


def build_chapter(filename, title, tags):
    text = (DATA / f"{filename}.txt").read_text(encoding="utf-8")
    blocks = []
    for section in text.strip().split("\n\n"):
        if section == "[分页]":
            blocks.append({"type": "pageBreak"})
        elif section.startswith("## "):
            blocks.append({"type": "heading", "attrs": {"level": 2},
                           "content": [{"type": "text", "text": section[3:]}]})
        else:
            blocks.append({"type": "paragraph", "content": [{"type": "text", "text": section}]})
    size = sum(len(re.findall(r"[\u4e00-\u9fff]", block["content"][0]["text"]))
               for block in blocks if block["type"] == "paragraph")
    if size <= 10_000 or sum(block["type"] == "pageBreak" for block in blocks) != 2:
        raise ValueError(f"{filename} must have over 10,000 Han characters and two page breaks")
    chapter = ChapterEdit(revision=None, action="publish", title=title, tags=tags, content=blocks)
    return chapter.model_dump(exclude={"revision", "action"}), size


def main():
    book_id = fixture_id("book")
    book = BookEdit(
        revision=None, action="publish", title="隅田川的下一班",
        summary="清澄白河的借阅室临时搬家，字幕编辑水野澪和导视设计师长谷川直人一起修好一盏旧灯。"
                "一份札幌的工作邀请，让他们开始商量如何在各自的生活里，给彼此留出见面的时间。",
        tags=["都市感情", "日本", "测试数据"],
    ).model_dump(exclude={"revision", "action"})
    chapters = [(fixture_id(key), *build_chapter(key, title, tags)) for key, title, tags in CHAPTERS]
    created = datetime.now(timezone.utc)
    with resources() as (db, _):
        db.novels.update_one(
            {"_id": book_id, "fixture": FIXTURE},
            {"$setOnInsert": {"created": created, "revision": 1, "info": book, "public": book,
                              "order": [chapter_id for chapter_id, _, _ in chapters]}},
            upsert=True,
        )
        for chapter_id, chapter, size in chapters:
            db.novel_chapters.update_one(
                {"_id": chapter_id, "book": book_id, "fixture": FIXTURE},
                {"$setOnInsert": {"created": created, "revision": 1, "public": chapter}},
                upsert=True,
            )
            print(f"{chapter['title']} {size} Han characters • /novels/{book_id}/{chapter_id}")
    print(f"{book['title']} • /novels/{book_id}")


if __name__ == "__main__":
    main()
