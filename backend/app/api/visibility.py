from fastapi import HTTPException
from pydantic import BaseModel, StrictBool


# Documents created before the visibility setting are shown by default.
VISIBLE = {"visible": {"$ne": False}}


class Visibility(BaseModel):
    visible: StrictBool


def set_visibility(collection, key, body):
    result = collection.update_one(key, {"$set": {"visible": body.visible}})
    if not result.matched_count:
        raise HTTPException(404, "内容不存在")
    return body
