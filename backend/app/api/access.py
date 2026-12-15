from contextlib import contextmanager
from datetime import datetime, timezone
from fcntl import LOCK_EX, flock
from tempfile import gettempdir
from typing import Annotated

from bson import ObjectId
from bson.codec_options import CodecOptions
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StrictBool, StringConstraints, field_validator
from pymongo.errors import DuplicateKeyError

from app.api.auth import browser_request, session_identity
from app.services.accounts import password_hash
from app.services.roles import (MEMBER, OWNER, PERMISSIONS, PRESETS, PUBLISH_PERMISSIONS,
                                display_name, role_key)


def owner_only(user=Depends(session_identity)):
    if not user["owner"]:
        raise HTTPException(403, "仅站主可管理角色与账号")


router = APIRouter(prefix="/admin/access", tags=["角色与账号"],
                   dependencies=[Depends(browser_request), Depends(owner_only)])
RoleName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class Version(BaseModel):
    revision: int = Field(ge=0)


class Role(BaseModel):
    name: RoleName
    permissions: list[str] = Field(max_length=len(PERMISSIONS))

    @field_validator("permissions")
    @classmethod
    def valid_permissions(cls, values):
        if set(values) - set(PERMISSIONS) or any(
            publish in values and edit not in values for publish, edit in PUBLISH_PERMISSIONS.items()
        ):
            raise ValueError("发布需要编辑权限")
        return sorted(set(values))


class RoleRef(Version):
    id: RoleName


class RoleUpdate(Role, RoleRef):
    pass


class Password(BaseModel):
    password: str = Field(min_length=8, max_length=128)
    must_change_password: StrictBool = True


class RoleChoice(BaseModel):
    role: RoleName
    custom_role: RoleRef | None = None


class Account(Password, RoleChoice):
    username: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True,
                                               pattern=r"^[a-z0-9_-]{3,64}$")]
    role: RoleName = MEMBER


class Reset(Password, Version):
    pass


class Assignment(Version, RoleChoice):
    pass


class Status(Version):
    disabled: StrictBool


@contextmanager
def role_lock():
    # Serialize role deletion with assignment and creation inside the API container.
    with open(f"{gettempdir()}/journal-roles.lock", "a") as lock:
        flock(lock, LOCK_EX)
        yield


def catalog(db):
    roles = {key: {"name": key or MEMBER, "permissions": permissions, "custom": False}
             for key, permissions in PRESETS.items()}
    for r in db.roles.find().sort("name", 1):
        roles[r["_id"]] = {"id": r["_id"], "name": display_name(r), "permissions": r["permissions"],
                           "custom": True, "revision": r.get("revision", 0)}
    return roles


def assignable_key(db, body):
    for key, role in catalog(db).items():
        if role["name"] != body.role:
            continue
        if body.custom_role and (key != body.custom_role.id or role.get("revision") != body.custom_role.revision):
            break
        return key
    raise HTTPException(409, "角色已变化，请刷新后重新选择")


def check_name(db, name, editing=None):
    if name == OWNER or any(r["name"] == name and (not r["custom"] or key != editing)
                            for key, r in catalog(db).items()):
        raise HTTPException(409, "角色名已存在")


def versioned(key, revision):
    return {"_id": key, "revision": revision if revision else {"$in": [None, 0]}}


@router.get("")
def overview(request: Request):
    db = request.app.state.db
    roles = catalog(db)
    accounts = []
    fields = ("role", "nickname", "created", "last_login", "disabled", "must_change_password",
              "revision", "history")
    collection = db.accounts.with_options(codec_options=CodecOptions(tz_aware=True))
    for a in collection.find({}, dict.fromkeys(fields, 1)).sort("_id", 1):
        key = role_key(a)
        accounts.append({
            "username": a["_id"], "nickname": a.get("nickname", a["_id"]),
            "role": roles[key]["name"] if key in roles else key,
            "disabled": a.get("disabled", False), "must_change_password": a.get("must_change_password", False),
            "revision": a.get("revision", 0), "history": a.get("history", []),
            "created": a.get("created"), "last_login": a.get("last_login"),
        })
    return {"roles": list(roles.values()), "accounts": accounts}


@router.post("/roles", status_code=201)
def create_role(body: Role, request: Request):
    db = request.app.state.db
    with role_lock():
        check_name(db, body.name)
        db.roles.insert_one({"_id": str(ObjectId()), **body.model_dump(), "revision": 0})
    return {"ok": True}


@router.put("/roles")
def update_role(body: RoleUpdate, request: Request):
    db = request.app.state.db
    with role_lock():
        check_name(db, body.name, body.id)
        result = db.roles.update_one(versioned(body.id, body.revision), {
            "$set": {"name": body.name, "permissions": body.permissions}, "$inc": {"revision": 1},
        })
        if not result.matched_count:
            raise HTTPException(409, "角色已变化，请核对最新权限")
    return {"ok": True}


@router.delete("/roles")
def delete_role(body: RoleRef, request: Request):
    db = request.app.state.db
    with role_lock():
        if db.accounts.find_one({"role": body.id}, {"_id": 1}):
            raise HTTPException(409, "仍有账号使用该角色，请先重新分配")
        if not db.roles.delete_one(versioned(body.id, body.revision)).deleted_count:
            raise HTTPException(409, "角色已变化，请刷新后重试")
    return {"ok": True}


def event(action):
    return {"action": action, "time": datetime.now(timezone.utc)}


@router.post("/accounts", status_code=201)
def create_account(body: Account, request: Request):
    if body.username == "admin":
        raise HTTPException(400, "站主账号受保护")
    db = request.app.state.db
    encoded = password_hash(body.password)
    with role_lock():
        key = assignable_key(db, body)
        try:
            db.accounts.insert_one({
                "_id": body.username, "role": key, "password": encoded,
                "must_change_password": body.must_change_password, "created": datetime.now(timezone.utc),
                "history": [event(f"创建账号，分配为{body.role}")],
            })
        except DuplicateKeyError as exc:
            raise HTTPException(409, "账号已存在") from exc
    return {"ok": True}


def change(db, username, body, action, update):
    if username == "admin":
        raise HTTPException(400, "站主账号受保护，请在「我的账号」中操作")
    update["$inc"] = {"revision": 1}
    update["$push"] = {"history": {"$each": [event(action)], "$slice": -10}}
    if not db.accounts.update_one(versioned(username, body.revision), update).matched_count:
        raise HTTPException(409, "账号已变化，请核对最新状态后重试")
    return {"ok": True}


@router.put("/accounts/{username}/role")
def assign(username: str, body: Assignment, request: Request):
    db = request.app.state.db
    with role_lock():
        key = assignable_key(db, body)
        return change(db, username, body, f"分配为{body.role}", {"$set": {"role": key}})


@router.put("/accounts/{username}/status")
def status(username: str, body: Status, request: Request):
    update = {"$set": {"disabled": body.disabled}}
    if body.disabled:
        update["$unset"] = {"session": "", "expires": ""}
    return change(request.app.state.db, username, body, "禁用账号" if body.disabled else "启用账号", update)


@router.post("/accounts/{username}/logout")
def revoke(username: str, body: Version, request: Request):
    return change(request.app.state.db, username, body, "强制下线", {"$unset": {"session": "", "expires": ""}})


@router.post("/accounts/{username}/password")
def reset_password(username: str, body: Reset, request: Request):
    return change(request.app.state.db, username, body, "重置密码", {
        "$set": {"password": password_hash(body.password), "must_change_password": body.must_change_password},
        "$unset": {"session": "", "expires": "", "attempts": "", "window_end": ""},
    })
