"""Generate local Compose credentials on first run."""
from pathlib import Path
import os
from secrets import token_hex

path = Path(__file__).resolve().parents[1] / ".env"
try:
    with open(path, "x", opener=lambda name, flags: os.open(name, flags, 0o600)) as f:
        f.write(f"MONGO_PASSWORD={token_hex(24)}\nRUSTFS_PASSWORD={token_hex(24)}\n")
        f.write("WEB_BIND=127.0.0.1\nWEB_PORT=8080\n")
    print("Created .env")
except FileExistsError:
    print("Using existing .env")

# Upgrade existing installations while preserving storage credentials.
with path.open("r+") as env:
    lines = env.read().splitlines()
    if not any(line.startswith("ADMIN_INITIAL_PASSWORD=") for line in lines):
        env.write(f"\nADMIN_INITIAL_PASSWORD={token_hex(16)}\n")
        print("Initial admin password saved in .env")
    for key in ("R2_ACCOUNT_ID", "R2_BUCKET", "R2_ACCESS_KEY", "R2_SECRET_KEY"):
        if not any(line.startswith(f"{key}=") for line in lines):
            env.write(f"\n{key}=\n")
