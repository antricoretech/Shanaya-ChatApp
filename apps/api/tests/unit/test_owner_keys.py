from __future__ import annotations

import os

import pytest

from shanaya_api.reviews.owner_keys import ensure_private_key_directory, write_private_owner_key


def test_owner_key_is_written_mode_600_outside_repository(tmp_path):
    repo = tmp_path / "repository"
    repo.mkdir()
    secure = tmp_path / "private-review-keys"
    path = write_private_owner_key(
        {"A": "baseline", "B": "candidate"},
        key_id="review-round-1",
        directory=secure,
        repository_root=repo,
    )
    assert path.parent == secure
    assert path.stat().st_mode & 0o777 == 0o600
    assert secure.stat().st_mode & 0o777 == 0o700
    with pytest.raises(FileExistsError):
        write_private_owner_key({"A": "changed"}, key_id="review-round-1",
                                directory=secure, repository_root=repo)


def test_owner_key_directory_rejects_repository_paths(tmp_path):
    repo = tmp_path / "repository"
    repo.mkdir()
    with pytest.raises(ValueError, match="outside_repository"):
        ensure_private_key_directory(repo / "docs", repository_root=repo)


def test_owner_key_directory_rejects_symlink(tmp_path):
    real = tmp_path / "real"
    real.mkdir(mode=0o700)
    alias = tmp_path / "alias"
    os.symlink(real, alias)
    with pytest.raises(ValueError, match="must_not_be_symlink"):
        ensure_private_key_directory(alias)
