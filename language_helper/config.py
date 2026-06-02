from __future__ import annotations

import os
import shlex
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_env_file(path: Path | None = None) -> None:
    env_path = path or PROJECT_ROOT / ".env"
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key or key in os.environ:
            continue
        try:
            parsed = shlex.split(value, posix=True)
        except ValueError:
            parsed = [value.strip("'\"")]
        os.environ[key] = parsed[0] if parsed else ""


@dataclass(frozen=True)
class Settings:
    database_path: Path
    learning_documents_path: Path
    openai_api_key: str | None
    openai_model: str
    admin_emails: frozenset[str]
    enable_openai: bool

    @classmethod
    def from_env(cls, *, load_dotenv: bool = True) -> "Settings":
        if load_dotenv:
            load_env_file()

        admin_emails = {
            email.strip().lower()
            for email in os.environ.get("LANG_HELPER_ADMIN_EMAILS", "admin@example.com").split(",")
            if email.strip()
        }
        api_key = os.environ.get("OPENAI_API_KEY") or None
        enable_openai = os.environ.get("LANG_HELPER_DISABLE_OPENAI", "").lower() not in {
            "1",
            "true",
            "yes",
        }

        return cls(
            database_path=Path(os.environ.get("LANG_HELPER_DB_PATH", PROJECT_ROOT / "data" / "language_helper.sqlite3")),
            learning_documents_path=Path(
                os.environ.get("LANG_HELPER_DOCUMENTS_PATH", PROJECT_ROOT / "learning_documents")
            ),
            openai_api_key=api_key,
            openai_model=os.environ.get("OPENAI_MODEL", "gpt-5.5"),
            admin_emails=frozenset(admin_emails),
            enable_openai=bool(api_key and enable_openai),
        )

