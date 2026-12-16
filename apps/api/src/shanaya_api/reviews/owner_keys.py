"""Owner-only storage for blinded evaluation assignment mappings."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import stat
from typing import Any


_KEY_ID = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,119}$")


def _default_repository_root() -> Path:
    return Path(__file__).resolve().parents[5]


def ensure_private_key_directory(
    directory: Path | str | None = None,
    *,
    repository_root: Path | str | None = None,
) -> Path:
    """Create/check a private key directory outside the repository tree."""
    raw = Path(directory or os.environ.get("SHANAYA_REVIEW_KEY_DIR", "~/.shanaya-review-keys")).expanduser()
    if not raw.is_absolute():
        raise ValueError("review_key_directory_must_be_absolute")
    for component in (raw, *raw.parents):
        if component.exists() and component.is_symlink():
            raise ValueError("review_key_directory_must_not_be_symlink")
    if not raw.exists():
        try:
            raw.mkdir(mode=0o700, parents=False)
        except FileExistsError:
            if raw.is_symlink():
                raise ValueError("review_key_directory_must_not_be_symlink") from None
    if raw.is_symlink() or not raw.is_dir():
        raise ValueError("review_key_directory_must_be_directory")
    resolved = raw.resolve(strict=True)
    repo = Path(repository_root).resolve() if repository_root else _default_repository_root()
    if resolved == repo or repo in resolved.parents:
        raise ValueError("review_key_directory_must_be_outside_repository")
    info = resolved.stat()
    if hasattr(os, "getuid") and info.st_uid != os.getuid():
        raise ValueError("review_key_directory_must_be_owner_owned")
    os.chmod(resolved, 0o700)
    if stat.S_IMODE(resolved.stat().st_mode) != 0o700:
        raise ValueError("review_key_directory_permissions_invalid")
    return resolved


def write_private_owner_key(
    mapping: dict[str, Any],
    *,
    key_id: str,
    directory: Path | str | None = None,
    repository_root: Path | str | None = None,
) -> Path:
    """Write one new owner key atomically, refusing overwrite or symlinks."""
    if not _KEY_ID.fullmatch(key_id):
        raise ValueError("review_key_id_invalid")
    key_dir = ensure_private_key_directory(directory, repository_root=repository_root)
    path = key_dir / f"{key_id}.json"
    payload = (json.dumps(mapping, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    try:
        view = memoryview(payload)
        while view:
            written = os.write(fd, view)
            view = view[written:]
        os.fsync(fd)
        os.fchmod(fd, 0o600)
    except BaseException:
        os.close(fd)
        path.unlink(missing_ok=True)
        raise
    else:
        os.close(fd)
    if path.is_symlink() or stat.S_IMODE(path.stat().st_mode) != 0o600:
        path.unlink(missing_ok=True)
        raise ValueError("review_key_file_permissions_invalid")
    return path
