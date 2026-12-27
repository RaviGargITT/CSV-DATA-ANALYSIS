import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path


def database_path() -> Path:
    configured_path = os.environ.get("CSV_ANALYZER_DB")
    if configured_path:
        return Path(configured_path).expanduser()
    return Path.home() / ".csv-analyzer" / "platform.sqlite3"


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _current_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()
