from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, StringConstraints
from pymongo import ReturnDocument

from app.config import settings
from app.services.roles import identity
from app.services.accounts import matches, password_hash, token_hash

COOKIE = "journal_session"
COOKIE_PATH = "/api/v1"
SESSION_SECONDS = 12 * 3600


def browser_request(request: Request):
    if request.method != "GET" and request.headers.get("X-Journal-Request") != "1":
        raise HTTPException(403, "请求校验失败")


def signed_in_account(request: Request):
    token = request.cookies.get(COOKIE)
    account = token and request.app.state.db.accounts.find_one({
        "disabled": {"$ne": True}, "session": token_hash(token), "expires": {"$gt": datetime.now(timezone.utc)}
    })
    if not account:
        raise HTTPException(401, "请先登录")
    return account


def current_account(account=Depends(signed_in_account)):
    if account.get("must_change_password"):
        raise HTTPException(403, "请先修改临时密码")
    return account


def session_identity(request: Request, account=Depends(current_account)):
    return identity(request.app.state.db, account)


def require(permission):
    def check(user=Depends(session_identity)):
        if permission not in user["permissions"]:
            raise HTTPException(403, "当前角色没有此权限")
        return user
    return check


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class NicknameChange(BaseModel):
    nickname: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]


class PasswordChange(BaseModel):
    current: str = Field(min_length=1, max_length=128)
    replacement: str = Field(min_length=8, max_length=128)


router = APIRouter(prefix="/auth", tags=["账号"], dependencies=[Depends(browser_request)])


@router.post("/login")
def login(body: Credentials, request: Request, response: Response):
    accounts = request.app.state.db.accounts
    now = datetime.now(timezone.utc)
    username = body.username.strip().lower()
    accounts.update_one({"_id": username, "window_end": {"$lte": now}},
                        {"$unset": {"window_end": "", "attempts": ""}})
    account = accounts.find_one_and_update(
        {"_id": username, "disabled": {"$ne": True}, "$or": [{"attempts": {"$lt": 8}}, {"attempts": {"$exists": False}}]},
        {"$inc": {"attempts": 1}, "$max": {"window_end": now + timedelta(minutes=5)}},
    )
    if not account:
        if accounts.count_documents({"_id": username, "disabled": {"$ne": True}}, limit=1):
            raise HTTPException(429, "登录尝试过多，请五分钟后再试")
        raise HTTPException(401, "账号或密码错误")
    if not matches(body.password, account["password"]):
        raise HTTPException(401, "账号或密码错误")
    token = token_urlsafe(32)
    result = accounts.find_one_and_update({
        "_id": username, "disabled": {"$ne": True}, "password": account["password"],
    }, {
        "$set": {"last_login": now, "session": token_hash(token), "expires": now + timedelta(seconds=SESSION_SECONDS)},
        "$unset": {"attempts": "", "window_end": ""},
    }, return_document=ReturnDocument.AFTER)
    if not result:
        raise HTTPException(401, "请重新登录")
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, path=COOKIE_PATH,
                        httponly=True, secure=settings().cookie_secure, samesite="strict")
    return identity(request.app.state.db, result)


@router.get("/me")
def me(request: Request, account=Depends(signed_in_account)):
    return identity(request.app.state.db, account)


@router.put("/nickname")
def change_nickname(body: NicknameChange, request: Request, account=Depends(current_account)):
    db = request.app.state.db
    updated = db.accounts.find_one_and_update(
        {"_id": account["_id"], "session": account["session"]},
        {"$set": {"nickname": body.nickname}}, return_document=ReturnDocument.AFTER,
    )
    if not updated:
        raise HTTPException(401, "请重新登录")
    return identity(db, updated)


@router.post("/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        request.app.state.db.accounts.update_one({"session": token_hash(token)},
                                                 {"$unset": {"session": "", "expires": ""}})
    response.delete_cookie(COOKIE, path=COOKIE_PATH)
    return {"ok": True}


@router.post("/password")
def change_password(body: PasswordChange, request: Request, response: Response,
                    account=Depends(signed_in_account)):
    if not matches(body.current, account["password"]):
        raise HTTPException(400, "当前密码错误")
    if body.current == body.replacement:
        raise HTTPException(400, "新密码须与当前密码不同")
    changed = request.app.state.db.accounts.update_one(
        {"_id": account["_id"], "session": account["session"]},
        {"$set": {"password": password_hash(body.replacement)},
         "$inc": {"revision": 1},
         "$unset": {"session": "", "expires": "", "attempts": "", "window_end": "", "must_change_password": ""}},
    )
    if not changed.matched_count:
        raise HTTPException(401, "请重新登录")
    response.delete_cookie(COOKIE, path=COOKIE_PATH)
    return {"ok": True}
