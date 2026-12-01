import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env():
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


load_env()


def get(name, default=None):
    return os.environ.get(name, default)


def password():
    pw = get("MARIADB_ROOT_PASSWORD")
    if not pw:
        raise SystemExit("MARIADB_ROOT_PASSWORD is not set. Copy .env.example to .env and edit it.")
    return pw


MAIN_PORT = int(get("DB_PORT", "33306"))      # server with the data
REPLAY_PORT = int(get("DB_REPLAY_PORT", "33307"))  # second, empty server for the context recorder
HOST = get("DB_HOST", "127.0.0.1")
DATABASE = "shop"
