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
PRESETS = {EDITOR: [EDIT, PUBLISH], "评论审核员": [MODERATE]}


def role_name(account):
    return OWNER if account["_id"] == "admin" else account.get("role", EDITOR)


def identity(db, account):
    name = role_name(account)
    owner = account["_id"] == "admin"
    if owner:
        permissions = list(PERMISSIONS)
    elif name in PRESETS:
        permissions = PRESETS[name]
    else:
        role = db.roles.find_one({"_id": name})
        permissions = role["permissions"] if role else []
    return {"username": account["_id"], "nickname": account.get("nickname", account["_id"]),
            "role": name, "owner": owner, "permissions": permissions}
