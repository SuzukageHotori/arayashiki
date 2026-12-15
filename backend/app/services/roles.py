EDIT = "articles.edit"
PUBLISH = "articles.publish"
MODERATE = "comments.moderate"
VIEW_NOVELS = "novels.view"
EDIT_NOVELS = "novels.edit"
PUBLISH_NOVELS = "novels.publish"
VIEW_ASMR = "asmr.view"
EDIT_ASMR = "asmr.edit"
PUBLISH_ASMR = "asmr.publish"
VIEW_MUSIC = "music.view"
EDIT_MUSIC = "music.edit"
PUBLISH_MUSIC = "music.publish"
PUBLISH_PERMISSIONS = {PUBLISH: EDIT, PUBLISH_NOVELS: EDIT_NOVELS, PUBLISH_ASMR: EDIT_ASMR, PUBLISH_MUSIC: EDIT_MUSIC}
PERMISSIONS = (EDIT, PUBLISH, MODERATE, VIEW_NOVELS, EDIT_NOVELS, PUBLISH_NOVELS,
               VIEW_ASMR, EDIT_ASMR, PUBLISH_ASMR, VIEW_MUSIC, EDIT_MUSIC, PUBLISH_MUSIC)
OWNER = "站主"
EDITOR = "编辑"
MEMBER = "普通用户"
# Explicit null is the basic account. Missing role still means a legacy editor.
PRESETS = {None: [], EDITOR: [EDIT, PUBLISH], "评论审核员": [MODERATE]}


def role_key(account):
    return OWNER if account["_id"] == "admin" else account.get("role", EDITOR)


def display_name(role):
    # Existing installations may already have a custom role called 普通用户.
    return role.get("name", "普通用户（自定义）" if role["_id"] == MEMBER else role["_id"])


def identity(db, account):
    key = role_key(account)
    owner = account["_id"] == "admin"
    name = MEMBER if key is None else key
    if owner:
        permissions = list(PERMISSIONS)
    elif key in PRESETS:
        permissions = PRESETS[key]
    else:
        role = db.roles.find_one({"_id": key})
        permissions = role["permissions"] if role else []
        if role:
            name = display_name(role)
    restricted = account.get("must_change_password", False)
    return {"username": account["_id"], "nickname": account.get("nickname", account["_id"]),
            "role": name, "owner": owner and not restricted, "permissions": [] if restricted else permissions,
            "must_change_password": restricted}
