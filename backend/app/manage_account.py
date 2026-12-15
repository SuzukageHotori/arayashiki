"""Create a publishing account or recover its password from the server console."""
import argparse
import re
from datetime import datetime, timezone
from getpass import getpass

from pymongo.errors import DuplicateKeyError

from app.services.roles import EDITOR
from app.services.accounts import password_hash
from app.services.resources import resources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("create", "reset-password"))
    parser.add_argument("username", help="3–64 letters, digits, underscores or hyphens")
    args = parser.parse_args()
    username = args.username.strip().lower()
    if not re.fullmatch(r"[a-z0-9_-]{3,64}", username):
        parser.error("Invalid username")
    password = getpass("New password (8–128 characters): ")
    if not 8 <= len(password) <= 128 or password != getpass("Confirm password: "):
        parser.error("Password length or confirmation did not match")

    with resources() as (db, _):
        encoded = password_hash(password)
        if args.action == "create":
            try:
                db.accounts.insert_one({"_id": username, "password": encoded, "role": EDITOR,
                                        "created": datetime.now(timezone.utc)})
            except DuplicateKeyError:
                parser.error("Account already exists")
        else:
            result = db.accounts.update_one(
                {"_id": username}, {"$set": {"password": encoded},
                                    "$inc": {"revision": 1},
                                    "$unset": {"session": "", "expires": "", "attempts": "",
                                               "window_end": "", "must_change_password": ""}},
            )
            if not result.matched_count:
                parser.error("Account does not exist")
    print("Account updated")


if __name__ == "__main__":
    main()
