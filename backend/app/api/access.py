from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StringConstraints, field_validator
from pymongo.errors import DuplicateKeyError

from app.api.auth import browser_request, session_identity
from app.services.accounts import password_hash
from app.services.roles import EDIT, EDITOR, OWNER, PERMISSIONS, PRESETS, PUBLISH_PERMISSIONS, role_name


def owner_only(user=Depends(session_identity)):
    if not user["owner"]:
        raise HTTPException(403, "仅站主可管理角色与账号")


router = APIRouter(prefix="/admin/access", tags=["角色与账号"],
                   dependencies=[Depends(browser_request), Depends(owner_only)])
RoleName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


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


class RoleUpdate(Role):
    previous: list[str]


class Account(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True,
                                               pattern=r"^[a-z0-9_-]{3,64}$")]
    password: str = Field(min_length=8, max_length=128)
    role: RoleName


class Assignment(BaseModel):
    role: RoleName
    previous: RoleName


def check_custom(name):
    if name in PRESETS or name == OWNER:
        raise HTTPException(400, "系统角色不能修改")


def check_assignable(db, name):
    if name == OWNER or (name not in PRESETS and not db.roles.find_one({"_id": name})):
        raise HTTPException(400, "请选择有效角色")


@router.get("")
def overview(request: Request):
    db = request.app.state.db
    roles = [{"name": name, "permissions": permissions, "custom": False}
             for name, permissions in PRESETS.items()]
    roles.extend({"name": r["_id"], "permissions": r["permissions"], "custom": True}
                 for r in db.roles.find().sort("_id", 1))
    accounts = [{"username": a["_id"], "role": role_name(a)}
                for a in db.accounts.find({}, {"role": 1}).sort("_id", 1)]
    return {"roles": roles, "accounts": accounts}


@router.post("/roles", status_code=201)
def create_role(body: Role, request: Request):
    check_custom(body.name)
    try:
        request.app.state.db.roles.insert_one({"_id": body.name, "permissions": body.permissions})
    except DuplicateKeyError as exc:
        raise HTTPException(409, "角色名已存在") from exc
    return {"ok": True}


@router.put("/roles")
def update_role(body: RoleUpdate, request: Request):
    check_custom(body.name)
    result = request.app.state.db.roles.update_one(
        {"_id": body.name, "permissions": body.previous}, {"$set": {"permissions": body.permissions}})
    if not result.matched_count:
        raise HTTPException(409, "角色已变化，请刷新后重试")
    return {"ok": True}


@router.post("/accounts", status_code=201)
def create_account(body: Account, request: Request):
    db = request.app.state.db
    check_assignable(db, body.role)
    try:
        db.accounts.insert_one({"_id": body.username, "role": body.role, "password": password_hash(body.password)})
    except DuplicateKeyError as exc:
        raise HTTPException(409, "账号已存在") from exc
    return {"ok": True}


@router.put("/accounts/{username}/role")
def assign(username: str, body: Assignment, request: Request):
    if username == "admin":
        raise HTTPException(400, "站主账号的角色固定")
    db = request.app.state.db
    check_assignable(db, body.role)
    query = {"_id": username, "role": body.previous}
    if body.previous == EDITOR:
        query["role"] = {"$in": [None, EDITOR]}
    if not db.accounts.update_one(query, {"$set": {"role": body.role}}).matched_count:
        raise HTTPException(409, "账号角色已变化，请刷新后重试")
    return {"ok": True}
