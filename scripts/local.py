"""Safe local Shanaya development lifecycle and backup tools.

All owned secrets and data live outside the checkout. The compose project name
is fixed and local-specific; commands never remove its volume or touch another
project. Destructive migration tests continue to use tests/migration_safety.py.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "shanaya-local-product"
ENV_NAME = ".env"
STATE_ENV = "SHANAYA_LOCAL_STATE_DIR"
PROFILE_ENV = "SHANAYA_LLM_PROFILE_PATH"
EXPECTED_MODEL = "shanaya-qwen3-14b"
EXPECTED_HASH = "500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0"
EXPECTED_SIZE = 9001752960
EXPECTED_EMBEDDING_VERSION = "qwen3-embedding-0.6b-97b0c614-cpu"


class LocalError(RuntimeError):
    pass


def state_dir() -> Path:
    override = os.environ.get(STATE_ENV)
    if override:
        path = Path(override).expanduser().resolve()
    elif sys.platform == "darwin":
        path = Path.home() / "Library" / "Application Support" / "Shanaya" / "local-product"
    else:
        path = Path.home() / ".local" / "share" / "shanaya" / "local-product"
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        path.chmod(0o700)
    except OSError:
        pass
    return path


def env_path() -> Path:
    return state_dir() / ENV_NAME


def parse_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def port_is_free(port: int) -> bool:
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
        try:
            sock.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def allocate_ports() -> dict[str, int]:
    used: set[int] = set()
    ports: dict[str, int] = {}
    for key, start in (("SHANAYA_DB_PORT", 55450), ("SHANAYA_REDIS_PORT", 56399),
                       ("SHANAYA_SMTP_PORT", 12050), ("SHANAYA_MAILPIT_UI_PORT", 19050),
                       ("SHANAYA_LOCAL_API_PORT", 8010), ("SHANAYA_LOCAL_WEB_PORT", 3010),
                       ("SHANAYA_LOCAL_EMBED_PORT", 19103)):
        selected = next((port for port in range(start, start + 100) if port not in used and port_is_free(port)), None)
        if selected is None:
            raise LocalError(f"No free local port in the reserved range beginning at {start}.")
        used.add(selected)
        ports[key] = selected
    return ports


def validate_profile(path_value: str) -> Path:
    path = Path(path_value).expanduser().resolve()
    try:
        data = json.loads(path.read_text())
        artifact = Path(data["artifact_path"]).expanduser()
        stat = artifact.stat()
    except (OSError, ValueError, KeyError, TypeError):
        raise LocalError("The accepted local Qwen profile or artifact is unavailable; use its existing verified profile.") from None
    expected = (
        data.get("model_key") == EXPECTED_MODEL
        and data.get("quantization") == "Q4_K_M"
        and data.get("sha256") == EXPECTED_HASH
        and stat.st_size == EXPECTED_SIZE
        and data.get("artifact_mtime_ns") == stat.st_mtime_ns
    )
    if not expected:
        raise LocalError("The local model profile does not match the accepted Task 005 artifact identity.")
    return path


def init_env(profile: str | None) -> Path:
    target = env_path()
    if target.exists():
        raise LocalError("A local environment file already exists; it was not overwritten.")
    profile_value = profile or os.environ.get(PROFILE_ENV)
    if not profile_value:
        candidate = ROOT / "apps" / "api" / ".env.llm-profile.json"
        if candidate.is_file():
            profile_value = str(candidate)
    if not profile_value:
        raise LocalError("Provide --profile or SHANAYA_LLM_PROFILE_PATH for the accepted local model profile.")
    profile_path = validate_profile(profile_value)
    ports = allocate_ports()
    db_password = secrets.token_hex(32)
    postgres_password = secrets.token_hex(32)
    redis_password = secrets.token_hex(32)
    operator_password = secrets.token_hex(32)
    outbox_key = __import__("base64").urlsafe_b64encode(secrets.token_bytes(32)).decode()
    memory_key = __import__("base64").urlsafe_b64encode(secrets.token_bytes(32)).decode()
    rows = {
        "SHANAYA_ENVIRONMENT": "development",
        "SHANAYA_BILLING_SIMULATOR_ENABLED": "true",
        "SHANAYA_PRIVATE_MEMORY_ENABLED": "false",
        "SHANAYA_PRIVATE_MEMORY_PRIVACY_GATE_APPROVED": "false",
        "SHANAYA_MEMORY_ENCRYPTION_KEY": memory_key,
        "SHANAYA_DB_USER": "shanaya",
        "SHANAYA_DB_NAME": "shanaya_local_product",
        "SHANAYA_DB_PASSWORD": db_password,
        "SHANAYA_POSTGRES_USER": "postgres",
        "SHANAYA_POSTGRES_PASSWORD": postgres_password,
        "SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD": operator_password,
        "SHANAYA_DB_HOST": "127.0.0.1",
        "SHANAYA_REDIS_PASSWORD": redis_password,
        "SHANAYA_REDIS_HOST": "127.0.0.1",
        "SHANAYA_REDIS_REQUIRED": "true",
        "SHANAYA_CORS_ORIGINS": json.dumps([
            f"http://localhost:{ports['SHANAYA_LOCAL_WEB_PORT']}",
            f"http://127.0.0.1:{ports['SHANAYA_LOCAL_WEB_PORT']}",
        ]),
        "SHANAYA_OUTBOX_KEY": outbox_key,
        "SHANAYA_PUBLIC_ORIGIN": f"http://localhost:{ports['SHANAYA_LOCAL_WEB_PORT']}",
        "SHANAYA_SESSION_IDLE_SECONDS": "1800",
        "SHANAYA_SESSION_ABSOLUTE_SECONDS": "86400",
        "SHANAYA_TRUSTED_PROXY_ADDRESSES": "[]",
        "SHANAYA_SECURITY_METADATA_RETENTION_DAYS": "30",
        "SHANAYA_POLICY_VERSION": "development-v1",
        "SHANAYA_SMTP_HOST": "127.0.0.1",
        "SHANAYA_SMTP_SENDER": "no-reply@shanaya.local",
        "SHANAYA_SMTP_START_TLS": "false",
        "SHANAYA_MEDIA_STORAGE_DIR": str(state_dir() / "media"),
        "SHANAYA_PERSONA_HISTORY_MESSAGES": "40",
        "SHANAYA_PERSONA_CONTEXT_TOKENS": "8192",
        "SHANAYA_PERSONA_OUTPUT_TOKENS": "512",
        "SHANAYA_PERSONA_SAFETY_TOKENS": "256",
        "SHANAYA_PERSONA_CONTEXT_BYTES": "65536",
        "SHANAYA_PERSONA_RELEASE": "baseline",
        "SHANAYA_KNOWLEDGE_RAG_ENABLED": "false",
        "SHANAYA_KNOWLEDGE_EMBEDDING_VERSION": EXPECTED_EMBEDDING_VERSION,
        "SHANAYA_KNOWLEDGE_RETRIEVAL_LIMIT": "4",
        "SHANAYA_KNOWLEDGE_CANDIDATE_LIMIT": "24",
        "SHANAYA_KNOWLEDGE_MIN_SIMILARITY": "0.45",
        "SHANAYA_KNOWLEDGE_MIN_HYBRID_SCORE": "0.015",
        "SHANAYA_KNOWLEDGE_CONTEXT_MAX_BYTES": "9000",
        "SHANAYA_LLM_ENABLED": "true",
        "SHANAYA_LLM_BASE_URL": "http://127.0.0.1:1234/v1",
        "SHANAYA_LLM_MODEL": EXPECTED_MODEL,
        "SHANAYA_LLM_PROFILE_PATH": str(profile_path),
        "SHANAYA_LLM_CONNECT_SECONDS": "3",
        "SHANAYA_LLM_FIRST_TOKEN_SECONDS": "30",
        "SHANAYA_LLM_READ_SECONDS": "20",
        "SHANAYA_LLM_TOTAL_SECONDS": "90",
        "SHANAYA_GENERATION_TOTAL_SECONDS": "120",
        "SHANAYA_GENERATION_LEASE_SECONDS": "20",
        "SHANAYA_GENERATION_PENDING_SECONDS": "60",
        "SHANAYA_GENERATION_RATE_LIMIT": "5",
        "SHANAYA_LOCAL_API_PORT": str(ports["SHANAYA_LOCAL_API_PORT"]),
        "SHANAYA_LOCAL_WEB_PORT": str(ports["SHANAYA_LOCAL_WEB_PORT"]),
        "SHANAYA_LOCAL_EMBED_PORT": str(ports["SHANAYA_LOCAL_EMBED_PORT"]),
        "SHANAYA_DB_PORT": str(ports["SHANAYA_DB_PORT"]),
        "SHANAYA_REDIS_PORT": str(ports["SHANAYA_REDIS_PORT"]),
        "SHANAYA_SMTP_PORT": str(ports["SHANAYA_SMTP_PORT"]),
        "SHANAYA_MAILPIT_UI_PORT": str(ports["SHANAYA_MAILPIT_UI_PORT"]),
    }
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        stream.write("# Shanaya local-only credentials; generated once and never committed.\n")
        for key, value in rows.items():
            stream.write(f"{key}={value}\n")
    try:
        target.chmod(0o600)
    except OSError:
        pass
    print("Created a private local environment file; credential values were not displayed.")
    return target


def compose(values: dict[str, str], *arguments: str, capture: bool = True) -> subprocess.CompletedProcess[str]:
    envfile = env_path()
    command = ["docker", "compose", "--project-name", PROJECT, "-f", str(ROOT / "compose.yaml"), "--env-file", str(envfile), *arguments]
    try:
        return subprocess.run(command, cwd=ROOT, env={**os.environ, **values}, text=True,
                              stdout=subprocess.PIPE if capture else None,
                              stderr=subprocess.PIPE if capture else None, check=False, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise LocalError(f"Docker Compose could not complete: {type(exc).__name__}.") from None


def need(command: str) -> None:
    if not shutil.which(command):
        raise LocalError(f"Required command '{command}' is missing. Install it, then retry.")


def scrub(text: str, values: dict[str, str]) -> str:
    for key in ("SHANAYA_DB_PASSWORD", "SHANAYA_POSTGRES_PASSWORD", "SHANAYA_REDIS_PASSWORD", "SHANAYA_OUTBOX_KEY", "SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD"):
        secret = values.get(key)
        if secret:
            text = text.replace(secret, "[REDACTED]")
    return text


def compose_checked(values: dict[str, str], *args: str) -> str:
    result = compose(values, *args)
    if result.returncode:
        details = scrub((result.stderr or result.stdout or "").strip(), values)
        raise LocalError(details[-2000:] or f"Docker Compose exited with {result.returncode}.")
    return result.stdout or ""


def database_identity(values: dict[str, str]) -> tuple[str, str, str, int]:
    sql = (
        "SELECT current_database(), (SELECT oid::text FROM pg_database WHERE datname=current_database()), "
        "COALESCE(to_regclass('public.alembic_version')::text, ''), "
        "(SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE');"
    )
    result = compose(values, "exec", "-T", "postgres", "psql", "-XAt", "-F", "|", "-U", "postgres", "-d", values["SHANAYA_DB_NAME"], "-c", sql)
    if result.returncode:
        raise LocalError("Could not read the isolated local database identity.")
    try:
        name, oid, version_table, table_count = (result.stdout or "").strip().split("|")
        revision = ""
        if version_table:
            version_result = compose(values, "exec", "-T", "postgres", "psql", "-XAt", "-F", "|", "-U", "postgres", "-d", values["SHANAYA_DB_NAME"], "-c", "SELECT string_agg(version_num, ',') FROM public.alembic_version;")
            if version_result.returncode:
                raise ValueError("Alembic revision query failed")
            revision = (version_result.stdout or "").strip()
        return name, oid, revision, int(table_count)
    except (ValueError, TypeError):
        raise LocalError("The local database identity query returned an unexpected result.") from None


def ensure_local_identity(values: dict[str, str]) -> tuple[str, str, str, int]:
    identity = database_identity(values)
    expected_port = int(values["SHANAYA_DB_PORT"])
    if (identity[0] != "shanaya_local_product" or expected_port == 5432
            or values.get("SHANAYA_DB_HOST") != "127.0.0.1"):
        raise LocalError("Refusing to operate: the database is not the loopback local-product database.")
    return identity


def expected_heads(values: dict[str, str]) -> set[str]:
    env = {**os.environ, "SHANAYA_ENV_FILE": str(env_path())}
    result = subprocess.run(["uv", "run", "--project", "apps/api", "--locked", "python", "-c",
                             "from shanaya_api.db.migrations import expected_heads; print(','.join(sorted(expected_heads())))"],
                            cwd=ROOT, env=env, text=True, capture_output=True, check=False)
    if result.returncode:
        raise LocalError("Could not read the repository's Alembic head; run uv sync --project apps/api --locked.")
    return set((result.stdout or "").strip().split(","))


def migrate_if_empty(values: dict[str, str]) -> None:
    name, _oid, revision, tables = ensure_local_identity(values)
    heads = expected_heads(values)
    rag_enabled = values.get("SHANAYA_KNOWLEDGE_RAG_ENABLED", "false").lower() == "true"
    applied_revs = set(revision.split(",")) if revision else set()
    compatible_revs = heads | ({"0012_private_memory_semantic", "0013_expand_knowledge_languages"} if not rag_enabled else {"0013_expand_knowledge_languages"})
    if applied_revs and applied_revs.issubset(compatible_revs):
        print(f"Local database is already at compatible revision: {revision}.")
        return
    if revision or tables:
        raise LocalError(
            f"Local database '{name}' is populated or on an incompatible revision ({revision or 'no revision'}). "
            f"Expected {','.join(sorted(heads))} (or 0012_private_memory_semantic with RAG disabled). "
            f"Run local:migrate after reviewing and backing it up."
        )
    print(f"Bootstrapping the fresh, empty database '{name}' with the current Alembic head.")
    env = {**os.environ, "SHANAYA_ENV_FILE": str(env_path())}
    command = ["uv", "run", "--project", "apps/api", "--locked", "alembic", "-c", "apps/api/alembic.ini", "upgrade", "head"]
    result = subprocess.run(command, cwd=ROOT, env=env, text=True, capture_output=True, check=False, timeout=600)
    if result.returncode:
        raise LocalError("Fresh local database migration failed; no other database was selected. See local logs and rerun doctor.")
    name_after, oid_after, revision_after, _tables = ensure_local_identity(values)
    if name_after != name or not revision_after or set(revision_after.split(",")) != heads:
        raise LocalError("Fresh database migration did not reach the expected revision; startup stopped.")
    print(f"Fresh local database migrated to {','.join(sorted(heads))} (database OID {oid_after}).")


def http_json(url: str, timeout: float = 3) -> tuple[int, Any]:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = response.read(1024 * 1024)
        return response.status, json.loads(data) if data else None


def verify_model(values: dict[str, str]) -> None:
    if values.get("SHANAYA_LLM_PROVIDER") == "cloud_api":
        base_url = values.get("SHANAYA_LLM_BASE_URL", "").rstrip("/")
        api_key = values.get("SHANAYA_LLM_API_KEY", "")
        model = values.get("SHANAYA_LLM_MODEL", "")
        if not base_url or not api_key or not model:
            raise LocalError("Cloud API inference requires SHANAYA_LLM_BASE_URL, SHANAYA_LLM_MODEL, and SHANAYA_LLM_API_KEY.")
        try:
            req = urllib.request.Request(
                f"{base_url}/models",
                headers={"Authorization": f"Bearer {api_key}", "User-Agent": "shanaya-local/1.0"},
            )
            with urllib.request.urlopen(req, timeout=8) as response:
                data = json.loads(response.read(1024 * 1024)).get("data", [])
            if not any(item.get("id") == model for item in data):
                raise ValueError("cloud model unavailable")
            return
        except Exception as exc:
            raise LocalError(f"Cloud API model '{model}' is not ready at {base_url}: {exc}") from None
    try:
        profile_path = validate_profile(values["SHANAYA_LLM_PROFILE_PATH"])
        with urllib.request.urlopen("http://127.0.0.1:1234/api/v1/models", timeout=3) as response:
            listing = json.loads(response.read(2 * 1024 * 1024))
        models = listing.get("models", [])
        entry = next(model for model in models if any(instance.get("id") == EXPECTED_MODEL for instance in model.get("loaded_instances", [])))
        instance = next(item for item in entry["loaded_instances"] if item.get("id") == EXPECTED_MODEL)
        if (entry.get("quantization", {}).get("name") != "Q4_K_M"
                or instance.get("config", {}).get("context_length") != 8192
                or instance.get("config", {}).get("parallel", 1) != 1):
            raise ValueError("model profile mismatch")
        with urllib.request.urlopen("http://127.0.0.1:1234/v1/models", timeout=3) as response:
            public_models = json.loads(response.read(1024 * 1024)).get("data", [])
        if not any(item.get("id") == EXPECTED_MODEL for item in public_models):
            raise ValueError("model alias unavailable")
        _ = profile_path
    except Exception:
        raise LocalError("Accepted Qwen model is not ready. Load the verified profile in LM Studio, then run local:doctor.") from None


def project_container_ids(values: dict[str, str]) -> list[str]:
    output = compose_checked(values, "ps", "--all", "-q")
    return [line.strip() for line in output.splitlines() if line.strip()]


def ownership_marker() -> Path:
    return state_dir() / "compose-owner.json"


def verify_project_ownership(values: dict[str, str]) -> list[str]:
    ids = project_container_ids(values)
    marker = ownership_marker()
    if not ids:
        return []
    if not marker.is_file():
        raise LocalError("A Compose project with this name already exists but has no local ownership marker; it was not touched.")
    try:
        data = json.loads(marker.read_text())
        env_hash = sha256(env_path())
        if data != {"project": PROJECT, "root": str(ROOT.resolve()), "env_sha256": env_hash}:
            raise ValueError("owner marker mismatch")
        inspected = subprocess.run(
            ["docker", "inspect", "--format", '{{index .Config.Labels "com.docker.compose.project.working_dir"}}|{{index .Config.Labels "com.docker.compose.project.config_files"}}', *ids],
            text=True, capture_output=True, check=False, timeout=20,
        )
        if inspected.returncode:
            raise ValueError("container labels unavailable")
        for line in inspected.stdout.splitlines():
            working_dir, config_files = line.split("|", 1)
            if working_dir != str(ROOT.resolve()) or str((ROOT / "compose.yaml").resolve()) not in config_files.split(","):
                raise ValueError("container owner mismatch")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        raise LocalError("The existing Compose project does not match this private local checkout; it was not touched.") from None
    return ids


def write_ownership_marker() -> None:
    marker = ownership_marker()
    payload = {"project": PROJECT, "root": str(ROOT.resolve()), "env_sha256": sha256(env_path())}
    descriptor = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        json.dump(payload, stream)


def ensure_private_dirs() -> Path:
    base = state_dir()
    for name in ("logs", "run", "backups", "media", "restore"):
        directory = base / name
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            directory.chmod(0o700)
        except OSError:
            pass
    return base


def process_file() -> Path:
    return state_dir() / "run" / "processes.json"


def process_info(pid: int) -> tuple[str, str] | None:
    result = subprocess.run(["ps", "-p", str(pid), "-o", "user=,command="], text=True, capture_output=True)
    if result.returncode or not result.stdout.strip():
        return None
    parts = result.stdout.strip().split(None, 1)
    if len(parts) != 2:
        return None
    cwd = subprocess.run(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"], text=True, capture_output=True)
    cwd_value = next((line[1:] for line in cwd.stdout.splitlines() if line.startswith("n")), "")
    return parts[1], cwd_value


def verified_owned_process(item: dict[str, Any]) -> bool:
    info = process_info(int(item["pid"]))
    if info is None:
        return False
    command, cwd = info
    expected = str(ROOT.resolve())
    patterns = ("shanaya_api.main:create_app", "shanaya_api.workers", "next/dist/bin/next", "shanaya_embedding_worker")
    return expected == cwd and any(pattern in command for pattern in patterns)


def stop_processes() -> None:
    path = process_file()
    if not path.exists():
        return
    try:
        items = json.loads(path.read_text())
    except (OSError, ValueError):
        raise LocalError("Local process manifest is unreadable; no process was stopped.") from None
    for item in reversed(items):
        pid = int(item.get("pid", 0))
        if pid <= 1:
            continue
        info = process_info(pid)
        if info is None:
            continue
        if not verified_owned_process(item):
            raise LocalError(f"Refusing to stop PID {pid}: its current command or working directory does not match this checkout.")
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            continue
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline and process_info(pid) is not None:
            time.sleep(0.2)
        if process_info(pid) is not None:
            if not verified_owned_process(item):
                raise LocalError(f"PID {pid} changed identity during shutdown; no force-stop was attempted.")
            os.killpg(pid, signal.SIGKILL)
    path.unlink(missing_ok=True)


def spawn_owned(name: str, command: list[str], env: dict[str, str], log_path: Path) -> dict[str, Any]:
    log = log_path.open("ab", buffering=0)
    child = subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                             stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    time.sleep(0.5)
    if child.poll() is not None:
        raise LocalError(f"The {name} process exited during startup; inspect its private log file.")
    return {"name": name, "pid": child.pid, "command": command, "started_at": datetime.now(timezone.utc).isoformat()}


def wait_url(url: str, *, expected: tuple[int, ...] = (200,), timeout: float = 45) -> Any:
    deadline = time.monotonic() + timeout
    last = "unavailable"
    while time.monotonic() < deadline:
        try:
            status, data = http_json(url, timeout=2)
            if status in expected:
                return data
            last = f"HTTP {status}"
        except Exception as exc:
            last = type(exc).__name__
        time.sleep(0.5)
    raise LocalError(f"Service did not become ready at {url} ({last}).")


def wait_http(url: str, *, expected: tuple[int, ...] = (200,), timeout: float = 45) -> int:
    deadline = time.monotonic() + timeout
    last = "unavailable"
    while time.monotonic() < deadline:
        try:
            request = urllib.request.Request(url, headers={"Accept": "text/html,*/*"})
            with urllib.request.urlopen(request, timeout=2) as response:
                if response.status in expected:
                    return response.status
                last = f"HTTP {response.status}"
        except urllib.error.HTTPError as exc:
            last = f"HTTP {exc.code}"
        except Exception as exc:
            last = type(exc).__name__
        time.sleep(0.5)
    raise LocalError(f"Web service did not become ready at {url} ({last}).")


def api_env(values: dict[str, str], *, embedding: bool = False) -> dict[str, str]:
    env = {**os.environ, "SHANAYA_ENV_FILE": str(env_path()), "SHANAYA_PUBLIC_ORIGIN": values["SHANAYA_PUBLIC_ORIGIN"]}
    if embedding:
        env["SHANAYA_KNOWLEDGE_EMBEDDING_WORKER_URL"] = f"http://127.0.0.1:{values['SHANAYA_LOCAL_EMBED_PORT']}"
    return env


def command_up(args: argparse.Namespace) -> None:
    if not env_path().exists():
        init_env(args.profile)
    values = parse_env(env_path())
    ensure_private_dirs()
    for name in ("docker", "uv", "node"):
        need(name)
    if not (ROOT / "node_modules/next/dist/bin/next").is_file():
        raise LocalError("Next.js dependencies are missing; run npm ci in this worktree first.")
    verify_model(values)
    # Never attach to an unknown same-named Compose project without this private
    # worktree's environment marker.
    verify_project_ownership(values)
    try:
        compose_checked(values, "config", "--quiet")
        print("Starting only the shanaya-local-product Compose project.")
        compose_checked(values, "up", "-d", "--build", "--wait")
        if project_container_ids(values) and not ownership_marker().exists():
            write_ownership_marker()
        migrate_if_empty(values)
        if not project_container_ids(values):
            raise LocalError("The local Compose project has no containers after startup.")
        process_file().parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if process_file().exists():
            stop_processes()
        api_port = values["SHANAYA_LOCAL_API_PORT"]
        web_port = values["SHANAYA_LOCAL_WEB_PORT"]
        base = ensure_private_dirs()
        env = api_env(values, embedding=args.with_embedding)
        items = []
        model_dir = os.environ.get("SHANAYA_MODEL_DIR")
        if args.with_embedding and (not model_dir or not (Path(model_dir).expanduser() / "model.safetensors").is_file()):
            raise LocalError("CPU embedding weights are unavailable. Set SHANAYA_MODEL_DIR to the approved local artifact; no download was attempted.")
        def record(item: dict[str, Any]) -> None:
            items.append(item)
            process_file().write_text(json.dumps(items, indent=2))
            process_file().chmod(0o600)
        record(spawn_owned("api", ["uv", "run", "--project", "apps/api", "--locked", "uvicorn", "shanaya_api.main:create_app", "--factory", "--host", "127.0.0.1", "--port", api_port, "--no-access-log", "--no-proxy-headers"], env, base / "logs/api.log"))
        record(spawn_owned("email-maintenance-worker", ["uv", "run", "--project", "apps/api", "--locked", "python", "-m", "shanaya_api.workers"], env, base / "logs/worker.log"))
        if args.with_embedding:
            worker_env = {**os.environ, "SHANAYA_MODEL_DIR": str(Path(model_dir).expanduser()), "SHANAYA_EMBED_DEVICE": "cpu",
                          "SHANAYA_EMBED_HOST": "127.0.0.1", "SHANAYA_EMBED_PORT": values["SHANAYA_LOCAL_EMBED_PORT"],
                          "SHANAYA_EMBED_LOCK_DIR": str(base / "embedding-lock")}
            record(spawn_owned("cpu-embedding-worker", ["uv", "run", "--project", "apps/embedding-worker", "--locked", "python", "-m", "shanaya_embedding_worker"], worker_env, base / "logs/embedding.log"))
        record(spawn_owned("next-web", ["node", "node_modules/next/dist/bin/next", "dev", "--hostname", "127.0.0.1", "--port", web_port],
                                 {**env, "SHANAYA_API_URL": f"http://127.0.0.1:{api_port}", "SHANAYA_STREAM_PROXY_TIMEOUT_MS": "150000",
                                  "SHANAYA_NEXT_DIST_DIR": ".next-local-product",
                                  "NEXT_PUBLIC_POLICY_VERSION": values.get("SHANAYA_POLICY_VERSION", "development-v1")}, base / "logs/web.log"))
        wait_url(f"http://127.0.0.1:{api_port}/v1/ready", timeout=90)
        wait_http(f"http://127.0.0.1:{web_port}/home", timeout=90)
        verify_model(values)
        print(f"Local Shanaya is ready: http://localhost:{web_port}")
        print(f"API: http://127.0.0.1:{api_port}/v1/health | Mailpit: http://127.0.0.1:{values['SHANAYA_MAILPIT_UI_PORT']}")
        rag_enabled = values.get("SHANAYA_KNOWLEDGE_RAG_ENABLED", "false").lower() == "true"
        qc_enabled = values.get("SHANAYA_QC_KNOWLEDGE_ENABLED", "false").lower() == "true"
        llm_label = (
            f"cloud_api ({values.get('SHANAYA_LLM_MODEL', 'configured')})"
            if values.get("SHANAYA_LLM_PROVIDER") == "cloud_api"
            else "local inference"
        )
        print(f"Inference: {llm_label} | RAG={'enabled' if rag_enabled else 'disabled'} | QC-KB={'enabled' if qc_enabled else 'disabled'}")
    except BaseException:
        try:
            stop_processes()
        except Exception:
            pass
        compose(values, "stop")
        raise


def command_down(_args: argparse.Namespace) -> None:
    if not env_path().exists():
        raise LocalError("No local-product environment exists; no processes or containers were touched.")
    values = parse_env(env_path())
    verify_project_ownership(values)
    stop_processes()
    compose_checked(values, "stop")
    print("Stopped only tracked local-product processes and this Compose project. Database volume and files remain intact.")


def command_billing_simulator(_args: argparse.Namespace) -> None:
    """Enable only the loopback local billing simulator; never changes credentials."""
    target = env_path()
    if not target.is_file() or target.stat().st_mode & 0o777 != 0o600:
        raise LocalError("A mode-0600 local environment is required; no file was changed.")
    values = parse_env(target)
    containers = project_container_ids(values)
    marker = ownership_marker()
    if containers:
        verify_project_ownership(values)
    old = target.read_text()
    key = "SHANAYA_BILLING_SIMULATOR_ENABLED"
    matches = re.findall(rf"(?m)^{key}=.*$", old)
    if len(matches) > 1:
        raise LocalError("Duplicate billing simulator settings were found; the environment was not changed.")
    if matches and matches[0] == f"{key}=true":
        print("Local billing simulator is already enabled; no environment values changed.")
        return
    replacement = re.sub(rf"(?m)^{key}=.*$", f"{key}=true", old)
    if not matches:
        replacement = old.rstrip("\n") + f"\n{key}=true\n"
    temp = target.with_name(f".env.billing-{uuid.uuid4().hex}.tmp")
    descriptor = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        stream.write(replacement)
    temp.chmod(0o600)
    os.replace(temp, target)
    if marker.is_file():
        payload = {"project": PROJECT, "root": str(ROOT.resolve()), "env_sha256": sha256(target)}
        updated = marker.with_name(f"compose-owner-{uuid.uuid4().hex}.tmp")
        updated.write_text(json.dumps(payload))
        updated.chmod(0o600)
        os.replace(updated, marker)
    print("Enabled local-only simulated billing. Restart the local API for it to take effect; no payment provider or credentials were used.")


def command_memory_key(_args: argparse.Namespace) -> None:
    """Provision a private memory encryption key without enabling memory."""
    target = env_path()
    if not target.is_file() or target.stat().st_mode & 0o777 != 0o600:
        raise LocalError("A mode-0600 local environment is required; no file was changed.")
    values = parse_env(target)
    if project_container_ids(values):
        verify_project_ownership(values)
    existing = values.get("SHANAYA_MEMORY_ENCRYPTION_KEY", "")
    if existing:
        from cryptography.fernet import Fernet
        try:
            Fernet(existing.encode())
        except (ValueError, TypeError):
            raise LocalError("An invalid memory key already exists; it was not changed.") from None
        print("A local memory encryption key is already provisioned; memory remains disabled.")
        return
    key = __import__("base64").urlsafe_b64encode(secrets.token_bytes(32)).decode()
    old = target.read_text()
    line = f"SHANAYA_MEMORY_ENCRYPTION_KEY={key}"
    replacement = re.sub(r"(?m)^SHANAYA_MEMORY_ENCRYPTION_KEY=.*$", line, old)
    if replacement == old:
        replacement = old.rstrip("\n") + f"\n{line}\n"
    temp = target.with_name(f".env.memory-{uuid.uuid4().hex}.tmp")
    descriptor = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        stream.write(replacement)
    temp.chmod(0o600); os.replace(temp, target)
    marker = ownership_marker()
    if marker.is_file():
        payload = {"project": PROJECT, "root": str(ROOT.resolve()), "env_sha256": sha256(target)}
        updated = marker.with_name(f"compose-owner-{uuid.uuid4().hex}.tmp")
        updated.write_text(json.dumps(payload)); updated.chmod(0o600); os.replace(updated, marker)
    print("Provisioned an owner-only private memory key. Memory and chat retrieval remain disabled; the key value was not displayed.")


def command_doctor(_args: argparse.Namespace) -> None:
    if not env_path().exists():
        raise LocalError("Private local environment is not configured. Run npm run local:up -- --profile <accepted-profile-path>.")
    values = parse_env(env_path())
    print(f"state_dir_private: {state_dir().stat().st_mode & 0o777 == 0o700}")
    print(f"env_file_private: {env_path().stat().st_mode & 0o777 == 0o600}")
    try:
        verify_model(values)
        if values.get("SHANAYA_LLM_PROVIDER") == "cloud_api":
            print(
                f"accepted_model: ready (cloud_api: {values.get('SHANAYA_LLM_MODEL', 'configured')}, "
                f"image: {values.get('SHANAYA_IMAGE_PROVIDER_MODE', 'pixverse')})"
            )
        else:
            print("accepted_model: ready (Qwen3-14B Q4_K_M, 8192 context, parallel=1)")
    except LocalError as exc:
        print(f"accepted_model: unavailable ({exc})")
    try:
        container_ids = project_container_ids(values)
        print(f"local_compose_containers: {len(container_ids)}")
    except LocalError as exc:
        print(f"local_compose_containers: unavailable ({exc})")
    for label, port in (("postgres", values["SHANAYA_DB_PORT"]), ("redis", values["SHANAYA_REDIS_PORT"]),
                        ("smtp", values["SHANAYA_SMTP_PORT"]), ("mailpit", values["SHANAYA_MAILPIT_UI_PORT"])):
        print(f"{label}_loopback_port: 127.0.0.1:{port}")
    try:
        api = wait_url(f"http://127.0.0.1:{values['SHANAYA_LOCAL_API_PORT']}/v1/ready", timeout=2)
        print(f"api_readiness: {api.get('status', 'unknown')}")
        wait_http(f"http://127.0.0.1:{values['SHANAYA_LOCAL_WEB_PORT']}/home", timeout=2)
        print(f"web: ready (HTTP 200)")
        identity = ensure_local_identity(values)
        print(f"database: {identity[0]}, oid={identity[1]}, revision={identity[2] or 'unmigrated'}, tables={identity[3]}")
    except Exception as exc:
        print(f"application_services: unavailable ({type(exc).__name__}: {exc})")
    try:
        _status, mail = http_json(f"http://127.0.0.1:{values['SHANAYA_MAILPIT_UI_PORT']}/api/v1/info", timeout=2)
        print(f"mailpit: ready ({mail.get('version', 'version hidden')})")
    except Exception:
        print("mailpit: unavailable")
    embed_port = values.get("SHANAYA_LOCAL_EMBED_PORT", "19102")
    try:
        _embed_status, embed_health = http_json(f"http://127.0.0.1:{embed_port}/health", timeout=2)
        if embed_health.get("ready"):
            print(f"embedding_worker: ready (127.0.0.1:{embed_port}, dimensions={embed_health.get('dimensions')})")
        else:
            print(f"embedding_worker: unready ({embed_health.get('detail_code', 'unknown')})")
    except Exception:
        worker = os.environ.get("SHANAYA_MODEL_DIR")
        if worker:
            print(f"embedding_artifact_configured: {(Path(worker).expanduser() / 'model.safetensors').is_file()}")
        else:
            print("embedding_worker: not running (start with --with-embedding)")


def command_smoke(_args: argparse.Namespace) -> None:
    if not env_path().exists():
        raise LocalError("Run local:up before local:smoke.")
    values = parse_env(env_path())
    api_port, web_port = values["SHANAYA_LOCAL_API_PORT"], values["SHANAYA_LOCAL_WEB_PORT"]
    for path in ("/v1/health", "/v1/ready"):
        status, body = http_json(f"http://127.0.0.1:{api_port}{path}")
        if status != 200:
            raise LocalError(f"API smoke failed at {path}.")
        print(f"PASS API {path}: {body.get('status', 'healthy')}")
    for route in ("/home", "/chat", "/moments", "/discover", "/membership", "/profile"):
        with urllib.request.urlopen(f"http://127.0.0.1:{web_port}{route}", timeout=8) as response:
            if response.status != 200:
                raise LocalError(f"Web smoke failed at {route}.")
        print(f"PASS WEB {route}: HTTP 200")
    verify_model(values)
    print("PASS local model identity and loaded configuration")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def backup_folder() -> Path:
    parent = ensure_private_dirs() / "backups"
    name = datetime.now(timezone.utc).strftime("shanaya-%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:12]
    target = parent / name
    target.mkdir(mode=0o700)
    return target


def run_pg_dump(values: dict[str, str], destination: Path) -> None:
    shell = 'export PGPASSWORD="$POSTGRES_PASSWORD"; exec pg_dump --format=custom --no-owner --no-privileges --host=127.0.0.1 --username=postgres "$SHANAYA_DB_NAME"'
    command = ["docker", "compose", "--project-name", PROJECT, "-f", str(ROOT / "compose.yaml"), "--env-file", str(env_path()),
               "exec", "-T", "postgres", "/bin/sh", "-ec", shell]
    try:
        with destination.open("xb") as output:
            destination.chmod(0o600)
            result = subprocess.run(command, cwd=ROOT, env={**os.environ, **values}, stdout=output, stderr=subprocess.PIPE, check=False, timeout=600)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise LocalError(f"pg_dump failed ({type(exc).__name__}); the existing database was not modified.") from None
    if result.returncode:
        destination.unlink(missing_ok=True)
        detail = scrub((result.stderr or b"").decode(errors="replace").strip(), values)
        raise LocalError(f"pg_dump failed with exit code {result.returncode}; the existing database was not modified. {detail[-1200:]}")


def command_backup(_args: argparse.Namespace) -> None:
    values = parse_env(env_path())
    verify_project_ownership(values)
    name, oid, revision, tables = ensure_local_identity(values)
    target = backup_folder()
    dump_path = target / "database.dump"
    run_pg_dump(values, dump_path)
    media_dir = state_dir() / "media"
    media_archive = None
    if media_dir.exists() and any(media_dir.iterdir()):
        media_archive = target / "media.tar.gz"
        with tarfile.open(media_archive, "x:gz") as archive:
            archive.add(media_dir, arcname="media", recursive=True)
        media_archive.chmod(0o600)
    manifest = {
        "format": "shanaya-local-backup-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {"project": PROJECT, "database": name, "oid": oid, "revision": revision, "public_table_count": tables},
        "artifacts": {"database.dump": {"bytes": dump_path.stat().st_size, "sha256": sha256(dump_path)},
                      **({"media.tar.gz": {"bytes": media_archive.stat().st_size, "sha256": sha256(media_archive)}} if media_archive else {})},
    }
    manifest_path = target / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    manifest_path.chmod(0o600)
    print(f"Created owner-only local backup: {target}")
    print(f"Verified source: {name} OID {oid}, revision {revision}, public tables {tables}.")


def command_restore(args: argparse.Namespace) -> None:
    values = parse_env(env_path())
    verify_project_ownership(values)
    source = Path(args.backup).expanduser().resolve()
    try:
        manifest = json.loads((source / "manifest.json").read_text())
        if manifest.get("format") != "shanaya-local-backup-v1":
            raise ValueError("backup format")
        dump_path = source / "database.dump"
        expected = manifest["artifacts"]["database.dump"]
        if dump_path.stat().st_size != expected["bytes"] or sha256(dump_path) != expected["sha256"]:
            raise ValueError("dump verification")
        media_info = manifest.get("artifacts", {}).get("media.tar.gz")
        if media_info:
            media_source = source / "media.tar.gz"
            if media_source.stat().st_size != media_info["bytes"] or sha256(media_source) != media_info["sha256"]:
                raise ValueError("media verification")
    except (OSError, ValueError, KeyError, TypeError):
        raise LocalError("Backup manifest or artifact integrity check failed; nothing was restored.") from None
    disposable = "shanaya_restore_" + uuid.uuid4().hex[:16]
    if not re.fullmatch(r"shanaya_restore_[0-9a-f]{16}", disposable):
        raise LocalError("Could not allocate a safe disposable database name.")
    marker_id = uuid.uuid4().hex
    create_sql = f'CREATE DATABASE "{disposable}" OWNER "postgres";'
    result = compose(values, "exec", "-T", "postgres", "psql", "-X", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-c", create_sql)
    if result.returncode:
        raise LocalError("Could not create a fresh restore target; no existing database was changed.")
    mark_sql = f"COMMENT ON DATABASE \"{disposable}\" IS 'shanaya-local-restore:v1:{marker_id}';"
    marked = compose(values, "exec", "-T", "postgres", "psql", "-X", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-c", mark_sql)
    if marked.returncode:
        raise LocalError(f"Fresh disposable database '{disposable}' exists but its restore marker was not verified; the source database and backup remain unchanged.")
    shell = 'export PGPASSWORD="$POSTGRES_PASSWORD"; exec pg_restore --exit-on-error --no-owner --no-privileges --host=127.0.0.1 --username=postgres --dbname="$1"'
    command = ["docker", "compose", "--project-name", PROJECT, "-f", str(ROOT / "compose.yaml"), "--env-file", str(env_path()),
               "exec", "-T", "postgres", "/bin/sh", "-ec", shell, "restore", disposable]
    with dump_path.open("rb") as stream:
        result = subprocess.run(command, cwd=ROOT, env={**os.environ, **values}, stdin=stream, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=900)
    if result.returncode:
        raise LocalError(f"Restore into disposable database '{disposable}' failed; the source database and backup remain unchanged.")
    restored_sql = "SELECT COALESCE((SELECT string_agg(version_num, ',') FROM alembic_version), '')"
    check = compose(values, "exec", "-T", "postgres", "psql", "-XAt", "-U", "postgres", "-d", disposable, "-c", restored_sql)
    restored_revision = (check.stdout or "").strip()
    expected = manifest.get("source", {}).get("revision", "")
    if check.returncode or restored_revision != expected:
        raise LocalError(f"The isolated restore target '{disposable}' was created but revision verification failed; source database was untouched.")
    print(f"Restored verified backup into isolated disposable database '{disposable}'.")
    if manifest.get("artifacts", {}).get("media.tar.gz"):
        restored_media = state_dir() / "restore" / disposable / "media"
        restored_media.parent.mkdir(mode=0o700, parents=True, exist_ok=False)
        with tarfile.open(source / "media.tar.gz", "r:gz") as archive:
            root = restored_media.parent.resolve()
            for member in archive.getmembers():
                target = (root / member.name).resolve()
                if root not in target.parents and target != root:
                    raise LocalError("Media archive contains an unsafe path; database restore completed but media extraction was skipped.")
            archive.extractall(restored_media.parent, filter="data")
        print(f"Media archive restored separately to {restored_media}.")


def command_migrate(_args: argparse.Namespace) -> None:
    values = parse_env(env_path())
    verify_project_ownership(values)
    name, oid, revision, tables = ensure_local_identity(values)
    heads = expected_heads(values)
    if revision and set(revision.split(",")) == heads:
        print("Local database is already at the current migration head.")
        return
    if not revision and tables:
        raise LocalError("The database has public tables without an Alembic revision; refusing to migrate.")
    if revision:
        answer = input(f"Type BACKUP to create a verified backup, then MIGRATE to update '{name}' OID {oid}: ").strip()
        if answer != "BACKUP":
            raise LocalError("Migration cancelled; no schema changes were made.")
        command_backup(argparse.Namespace())
        confirm = input("Type MIGRATE to apply the additive Alembic upgrade to this local database: ").strip()
        if confirm != "MIGRATE":
            raise LocalError("Migration cancelled; the backup remains available.")
    env = {**os.environ, "SHANAYA_ENV_FILE": str(env_path())}
    result = subprocess.run(["uv", "run", "--project", "apps/api", "--locked", "alembic", "-c", "apps/api/alembic.ini", "upgrade", "head"],
                            cwd=ROOT, env=env, text=True, capture_output=True, check=False, timeout=900)
    if result.returncode:
        raise LocalError("Migration failed. No retry or alternate database was attempted; inspect the local backup and logs.")
    ensure_local_identity(values)
    print(f"Explicit local migration completed for database '{name}'.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Isolated Shanaya local development operations.")
    sub = parser.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init", help="create a new owner-only environment file without replacing an existing one")
    init.add_argument("--profile", help="existing verified accepted Task 005 model profile")
    init.set_defaults(run=lambda args: print(f"Private environment ready at {init_env(args.profile)}"))
    up = sub.add_parser("up", help="start the dedicated local Compose project and application processes")
    up.add_argument("--profile", help="accepted model profile, required when generating the local environment")
    up.add_argument("--with-embedding", action="store_true", help="start the approved CPU embedding worker for isolated evaluation")
    up.set_defaults(run=command_up)
    for name, func, help_text in (
        ("down", command_down, "stop only tracked local-product processes and containers; preserve all volumes"),
        ("doctor", command_doctor, "read-only local service, model, environment and migration checks"),
        ("smoke", command_smoke, "check API, all six product routes and accepted model readiness"),
        ("backup", command_backup, "create a verified private backup without overwriting prior artifacts"),
        ("restore-to-disposable", command_restore, "restore a verified backup into a newly created disposable database"),
        ("migrate", command_migrate, "explicitly migrate only the dedicated local database"),
        ("billing-simulator", command_billing_simulator, "enable the local-only billing simulator without changing credentials"),
        ("memory-key", command_memory_key, "provision a private memory encryption key without enabling memory"),
    ):
        item = sub.add_parser(name, help=help_text)
        if name == "restore-to-disposable":
            item.add_argument("backup", help="directory containing a local manifest and verified artifacts")
        item.set_defaults(run=func)
    return parser


def main() -> int:
    if sys.version_info < (3, 12):
        print("Local Shanaya operations require Python 3.12 or newer; run through uv.", file=sys.stderr)
        return 2
    args = build_parser().parse_args()
    try:
        args.run(args)
        return 0
    except LocalError as exc:
        print(f"Local operation stopped: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
