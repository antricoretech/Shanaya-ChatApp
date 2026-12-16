"""Acquire and verify the approved Qwen3-Embedding-0.6B model for Shanaya App.

Downloads the exact pinned revision (97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3)
from Hugging Face and verifies all artifact sizes and checksums against
apps/embedding-worker/model_manifest.json.

Usage:
    uv run --project apps/embedding-worker python scripts/acquire_embedding_model.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

DEFAULT_DIR = Path.home() / ".local/share/shanaya/models/qwen3-embedding-0.6b-97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"


def verify_files(target_dir: Path, manifest: dict) -> list[str]:
    """Check which manifest files are missing or have incorrect sizes."""
    missing = []
    for rel_path, meta in manifest.get("files", {}).items():
        fpath = target_dir / rel_path
        if not fpath.is_file():
            missing.append(f"{rel_path} (missing)")
        elif fpath.stat().st_size != meta.get("size_bytes"):
            missing.append(f"{rel_path} (size mismatch: {fpath.stat().st_size} != {meta.get('size_bytes')})")
    return missing


def acquire_model(target_dir: Path):
    manifest_path = Path("apps/embedding-worker/model_manifest.json")
    if not manifest_path.is_file():
        # Fallback if executed from inside apps/embedding-worker
        manifest_path = Path("model_manifest.json")
    if not manifest_path.is_file():
        print("❌ FAILED: Cannot find apps/embedding-worker/model_manifest.json.")
        sys.exit(1)

    manifest = json.loads(manifest_path.read_text())
    repo_id = manifest["repository"]
    revision = manifest["revision"]

    print("=" * 70)
    print("SHANAYA APP — QWEN3 EMBEDDING MODEL ACQUISITION & VERIFICATION")
    print("=" * 70)
    print(f"Repository:  {repo_id}")
    print(f"Revision:    {revision}")
    print(f"Target Dir:  {target_dir}")
    print("=" * 70)

    target_dir.mkdir(parents=True, exist_ok=True)
    missing = verify_files(target_dir, manifest)

    if missing:
        print(f"\nModel artifacts missing or incomplete ({len(missing)} files).")
        print("Downloading approved snapshot from Hugging Face...")
        try:
            from huggingface_hub import snapshot_download
        except ImportError:
            print("❌ FAILED: 'huggingface_hub' is not installed.")
            print("   Run via: uv run --project apps/embedding-worker python scripts/acquire_embedding_model.py")
            sys.exit(1)

        snapshot_download(
            repo_id=repo_id,
            revision=revision,
            local_dir=str(target_dir),
            local_dir_use_symlinks=False,
        )
        print("✓ Download complete.")

    # Re-verify files
    remaining = verify_files(target_dir, manifest)
    if remaining:
        print(f"❌ FAILED: Artifact verification failed after download: {remaining}")
        sys.exit(1)

    # Verify model.safetensors sha256 checksum
    expected_sha256 = manifest["files"]["model.safetensors"]["sha256"]
    safetensors_path = target_dir / "model.safetensors"
    print("\nVerifying model.safetensors SHA-256 checksum (1.19 GB)...")
    with open(safetensors_path, "rb") as f:
        actual_sha256 = hashlib.file_digest(f, "sha256").hexdigest()

    if actual_sha256 != expected_sha256:
        print(f"❌ FAILED: SHA-256 checksum mismatch!")
        print(f"   Expected: {expected_sha256}")
        print(f"   Actual:   {actual_sha256}")
        sys.exit(1)

    print(f"✓ Checksum verified: {actual_sha256}")
    print("\n" + "=" * 70)
    print("🎉 SUCCESS: Qwen3-Embedding-0.6B model is verified and ready!")
    print("=" * 70)
    print("\nTo start the embedding worker, set the environment variable:")
    print(f'export SHANAYA_MODEL_DIR="{target_dir}"')
    print("npm run embed:worker\n")


def main():
    parser = argparse.ArgumentParser(description="Acquire approved Qwen3-Embedding-0.6B model")
    parser.add_argument("--local-dir", default=str(DEFAULT_DIR), help="Directory to store model artifacts")
    args = parser.parse_args()

    target_dir = Path(args.local_dir).expanduser().resolve()
    acquire_model(target_dir)


if __name__ == "__main__":
    main()
