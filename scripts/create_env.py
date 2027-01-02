"""Create .env from .env.example, filling in random secrets for local Docker."""

import base64
import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build_env(template: str) -> str:
    generated = {
        "POSTGRES_PASSWORD": secrets.token_hex(16),
        "AIRFLOW_JWT_SECRET": secrets.token_hex(32),
        "AIRFLOW_API_SECRET_KEY": secrets.token_hex(32),
        "AIRFLOW_FERNET_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
    }
    if hasattr(os, "getuid"):
        generated["AIRFLOW_UID"] = str(os.getuid())

    lines = []
    for line in template.splitlines():
        name = line.split("=", 1)[0]
        lines.append(f"{name}={generated[name]}" if name in generated else line)
    return "\n".join(lines) + "\n"


def main() -> None:
    target = ROOT / ".env"
    if target.exists():
        raise SystemExit(".env already exists; delete it first if you want new secrets.")
    content = build_env((ROOT / ".env.example").read_text())
    # Create with owner-only permissions so the secrets are never readable by others.
    with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as file:
        file.write(content)
    print("Created .env. Add your TIINGO_API_KEY before day 2.")


if __name__ == "__main__":
    main()
