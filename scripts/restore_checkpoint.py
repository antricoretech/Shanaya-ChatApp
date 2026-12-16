"""Recovery script to restore Shanaya project files from a verified checkpoint archive.

Usage:
    python scripts/restore_checkpoint.py [--dry-run]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKPOINT_DIR = ROOT / ".checkpoints"
DEFAULT_ARCHIVE = CHECKPOINT_DIR / "checkpoint_77376f53_phase0.tar.gz"
DEFAULT_MANIFEST = CHECKPOINT_DIR / "checkpoint_77376f53_manifest.json"


def restore(archive_path: Path, manifest_path: Path, dry_run: bool = False):
    if not archive_path.exists():
        raise FileNotFoundError(f"Archive not found: {archive_path}")
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    print(f"Restoring from: {archive_path.name}")
    print(f"Manifest records: {len(manifest)} files")
    print(f"Mode: {'DRY RUN (no writes)' if dry_run else 'ACTIVE RESTORATION'}")

    restored = 0
    with tarfile.open(archive_path, "r:gz") as tar:
        for member in tar.getmembers():
            extracted = tar.extractfile(member)
            if extracted is None:
                continue
            data = extracted.read()
            expected_sha = manifest.get(member.name, {}).get("sha256")
            actual_sha = hashlib.sha256(data).hexdigest()
            if expected_sha and actual_sha != expected_sha:
                raise ValueError(f"Integrity check failed for {member.name}")

            target_path = ROOT / member.name
            if not dry_run:
                target_path.parent.mkdir(parents=True, exist_ok=True)
                target_path.write_bytes(data)
            restored += 1

    print(f"Successfully verified & {'simulated restoration of' if dry_run else 'restored'} {restored} files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Restore checkpoint archive")
    parser.add_argument("--dry-run", action="store_true", help="Simulate without writing files")
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    restore(args.archive, args.manifest, dry_run=args.dry_run)
