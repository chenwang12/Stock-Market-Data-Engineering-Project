"""Create .env with random secrets for local Docker, or add settings that are new."""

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


def missing_settings(current: str, complete: str) -> list[str]:
    """Return setting lines from `complete` whose names are not in `current`."""
    names = {line.split("=", 1)[0].strip() for line in current.splitlines()}
    return [
        line
        for line in complete.splitlines()
        if "=" in line and not line.startswith("#") and line.split("=", 1)[0] not in names
    ]


def main() -> None:
    target = ROOT / ".env"
    content = build_env((ROOT / ".env.example").read_text())
    if target.exists():
        current = target.read_text()
        added = missing_settings(current, content)
        if added:
            separator = "" if current.endswith("\n") else "\n"
            with target.open("a") as file:
                file.write(separator + "\n".join(added) + "\n")
        names = ", ".join(line.split("=", 1)[0] for line in added)
        print(f"Added to .env: {names}" if added else ".env already has every setting.")
        return
    # Create with owner-only permissions so the secrets are never readable by others.
    with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as file:
        file.write(content)
    print("Created .env. Open it and fill in the empty settings.")


if __name__ == "__main__":
    main()
