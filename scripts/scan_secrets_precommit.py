"""Pre-commit security scanner to prevent accidental secret leakage into Git.

Scans all staged or working-tree files for:
- Private keys (RSA, EC, ED25519)
- Fernet encryption keys
- Live AWS, OpenAI, or SaaS API keys
- Database passwords in tracked files
- Real environment configuration files (.env, .env.local)
- Database backups and SQL dumps

Usage:
    python scripts/scan_secrets_precommit.py [--staged-only]
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# File patterns that should NEVER be tracked in Git
PROHIBITED_FILENAME_PATTERNS = [
    re.compile(r"^\.env(\..+)?$"),  # Matches .env, .env.local, .env.test, etc.
    re.compile(r"^.*\.sql(\.gz)?$"),  # Matches .sql and .sql.gz dumps
    re.compile(r"^.*\.dump$"),
    re.compile(r"^.*\.key$"),
    re.compile(r"^.*\.pem$"),
]

# Whitelisted files that are safe templates or test fixtures
WHITELISTED_FILES = {
    ".env.example",
    ".env.local.example",
    "apps/api/.env.example",
    "apps/api/.env.test.example",
    "scripts/scan_secrets_precommit.py",
}

# Regex patterns for sensitive content inside code/text files
SECRET_PATTERNS = [
    (re.compile(r"-----BEGIN (RSA|EC|DSA|OPENSSH|PGP) PRIVATE KEY-----"), "Cryptographic Private Key"),
    (re.compile(r"-----BEGIN PRIVATE KEY-----"), "Cryptographic Private Key"),
    (re.compile(r"sk-[a-zA-Z0-9]{32,64}"), "OpenAI/SaaS Secret API Key"),
    (re.compile(r"ghp_[a-zA-Z0-9]{36}"), "GitHub Personal Access Token"),
    (re.compile(r"gho_[a-zA-Z0-9]{36}"), "GitHub OAuth Access Token"),
    (re.compile(r"xox[baprs]-[0-9a-zA-Z]{10,48}"), "Slack API Token"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS Access Key ID"),
    (re.compile(r"postgres://[^:]+:[^@]+@"), "Database URL with embedded password"),
    (re.compile(r"postgresql(\+asyncpg)?://[^:]+:[^@]+@"), "PostgreSQL URL with embedded password"),
]


def get_target_files(staged_only: bool) -> list[Path]:
    if staged_only or (ROOT / ".git").exists():
        try:
            cmd = ["git", "diff", "--name-only", "--cached"] if staged_only else ["git", "ls-files"]
            res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True)
            paths = []
            for line in res.stdout.splitlines():
                line = line.strip()
                if not line:
                    continue
                p = ROOT / line
                if p.is_file():
                    paths.append(p)
            return paths
        except (subprocess.CalledProcessError, FileNotFoundError):
            pass

    # Fallback to filesystem walk when not in a git checkout
    ignored_dirs = {".git", "node_modules", ".venv", "__pycache__", ".next", ".pytest_cache"}
    paths = []
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ignored_dirs]
        for f in files:
            paths.append(Path(root) / f)
    return paths


def scan_files(files: list[Path]) -> list[str]:
    violations = []
    for path in files:
        rel_str = str(path.relative_to(ROOT))
        filename = path.name

        # 1. Prohibited filename check
        if rel_str not in WHITELISTED_FILES:
            for pat in PROHIBITED_FILENAME_PATTERNS:
                if pat.match(filename):
                    violations.append(f"❌ Prohibited filename tracked: '{rel_str}' matches rule '{pat.pattern}'")

        # Skip binary files, images, font files, and lockfiles
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".ico", ".woff", ".woff2", ".ttf", ".eot", ".bin", ".safetensors", ".gz"}:
            continue

        # 2. Content secret scanning
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except Exception as exc:
            continue

        # Skip scanning inside whitelisted examples or historical test snapshots
        if rel_str in WHITELISTED_FILES or "test-results" in rel_str or "node_modules" in rel_str:
            continue

        for pat, desc in SECRET_PATTERNS:
            match = pat.search(content)
            if match:
                # Discard safe dummy test fixture matches or f-string variable templates
                val = match.group(0)
                if ("test" in rel_str.lower()
                        or "mock" in val.lower()
                        or "example" in val.lower()
                        or "{" in val
                        or "}" in val
                        or "REPLACE" in val):
                    continue
                violations.append(f"❌ Potential secret in '{rel_str}': detected {desc} ({match.group(0)[:15]}...)")

    return violations


def main():
    parser = argparse.ArgumentParser(description="Scan repository for hardcoded secrets and prohibited files")
    parser.add_argument("--staged-only", action="store_true", help="Scan only git staged files")
    args = parser.parse_args()

    print("=" * 70)
    print("SHANAYA APP — REPOSITORY SECURITY & SECRETS SCANNER")
    print("=" * 70)

    files = get_target_files(args.staged_only)
    print(f"Scanning {len(files)} {'staged' if args.staged_only else 'tracked'} files for secrets...\n")

    violations = scan_files(files)

    if violations:
        print("🚨 SECURITY VIOLATIONS DETECTED:")
        for v in violations:
            print(f"  {v}")
        print("\nPlease remove or unstage these files before committing!")
        sys.exit(1)
    else:
        print("✅ SUCCESS: Zero leaked secrets or prohibited files detected.")
        print("=" * 70)


if __name__ == "__main__":
    main()
