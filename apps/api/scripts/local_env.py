"""Generate local-only credentials without displaying them or replacing files."""
import argparse
import base64
import os
import secrets
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--test", action="store_true")
parser.add_argument("--upgrade", action="store_true", help="append missing settings without replacing a private env file")
arguments = parser.parse_args()
root = Path(__file__).resolve().parents[1]
name = ".env.test" if arguments.test else ".env"
example = root / (name + ".example")
content = example.read_text()
target = root / name
if arguments.upgrade:
    if not target.exists():
        raise SystemExit(f"{name} does not exist; generate it first")
    original = target.read_text()
    present = {
        line.split("=", 1)[0]
        for line in original.splitlines()
        if "=" in line and not line.lstrip().startswith("#")
    }
    missing_lines = []
    for line in content.splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key in present:
            continue
        if value == "REPLACE_ME" and key in {
            "SHANAYA_DB_PASSWORD", "SHANAYA_POSTGRES_PASSWORD",
            "SHANAYA_REDIS_PASSWORD", "SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD",
        }:
            value = secrets.token_hex(24)
        elif key == "SHANAYA_OUTBOX_KEY":
            value = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
        missing_lines.append(f"{key}={value}")
    if missing_lines:
        with target.open("a") as file:
            if original and not original.endswith("\n"):
                file.write("\n")
            file.write("\n# Task 006 knowledge foundation settings (secrets generated locally).\n")
            file.write("\n".join(missing_lines) + "\n")
        os.chmod(target, 0o600)
    print(f"Updated {name} with missing settings (existing values preserved)")
    raise SystemExit(0)
for key in ("SHANAYA_DB_PASSWORD", "SHANAYA_POSTGRES_PASSWORD", "SHANAYA_REDIS_PASSWORD", "SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD"):
    content = content.replace(f"{key}=REPLACE_ME", f"{key}={secrets.token_hex(24)}")
content = content.replace("SHANAYA_OUTBOX_KEY=REPLACE_ME", "SHANAYA_OUTBOX_KEY=" + base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())
try:
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
except FileExistsError:
    raise SystemExit(f"{name} already exists; it was not overwritten") from None
with os.fdopen(descriptor, "w") as file:
    file.write(content)
print(f"Created {name} with local credentials (values hidden)")
