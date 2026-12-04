"""Connection settings. Values come from the environment or from a .env file
in the repository root (copy .env.example to .env). Nothing secret is stored
in the code itself."""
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


HOST = get("DB_HOST", "127.0.0.1")
MAIN_PORT = int(get("DB_PORT", "33306"))           # server that holds the data
REPLAY_PORT = int(get("DB_REPLAY_PORT", "33307"))  # second, EMPTY server for the context recorder
DATABASE = "shop"
