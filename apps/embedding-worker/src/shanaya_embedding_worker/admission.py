"""Single-host process and inference admission locks for the local model."""
from __future__ import annotations

from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import stat
import threading
import time
from typing import Iterator


class AdmissionRejected(RuntimeError):
    """A bounded queue or host resource guard rejected new work."""


class ServiceAlreadyRunning(RuntimeError):
    """Another process owns the local model service slot."""


def lock_directory(repository_root: Path | None = None) -> Path:
    raw = Path(os.environ.get("SHANAYA_EMBED_LOCK_DIR", "~/.shanaya-embedding")).expanduser()
    if not raw.is_absolute():
        raise ValueError("embedding_lock_directory_must_be_absolute")
    for component in (raw, *raw.parents):
        if component.exists() and component.is_symlink():
            raise ValueError("embedding_lock_directory_must_not_be_symlink")
    if not raw.exists():
        raw.mkdir(mode=0o700, parents=False)
    if raw.is_symlink() or not raw.is_dir():
        raise ValueError("embedding_lock_directory_invalid")
    resolved = raw.resolve(strict=True)
    root = repository_root.resolve() if repository_root else Path(__file__).resolve().parents[4]
    if resolved == root or root in resolved.parents:
        raise ValueError("embedding_lock_directory_must_be_outside_repository")
    if hasattr(os, "getuid") and resolved.stat().st_uid != os.getuid():
        raise ValueError("embedding_lock_directory_must_be_owner_owned")
    os.chmod(resolved, 0o700)
    if stat.S_IMODE(resolved.stat().st_mode) != 0o700:
        raise ValueError("embedding_lock_directory_permissions_invalid")
    return resolved


def _open_lock(path: Path) -> int:
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or (hasattr(os, "getuid") and info.st_uid != os.getuid()):
        os.close(fd)
        raise ValueError("embedding_lock_file_invalid")
    os.fchmod(fd, 0o600)
    return fd


class ServiceLock:
    """Process-lifetime singleton guard, held before model load through shutdown."""

    def __init__(self, directory: Path):
        self.path = directory / "model-service.lock"
        self.fd: int | None = None

    def acquire(self) -> None:
        fd = _open_lock(self.path)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(fd)
            raise ServiceAlreadyRunning("embedding_service_already_running") from None
        self.fd = fd

    def close(self) -> None:
        if self.fd is not None:
            fd, self.fd = self.fd, None
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)


class ExecutionLease:
    def __init__(self, admission: "ExecutionAdmission", fd: int, queue_wait_seconds: float):
        self._admission = admission
        self._fd: int | None = fd
        self.queue_wait_seconds = queue_wait_seconds

    def close(self) -> None:
        if self._fd is not None:
            fd, self._fd = self._fd, None
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)
                self._admission._release_slot()


class ExecutionAdmission:
    """A bounded local queue plus flock held for the whole model call."""

    def __init__(self, directory: Path, *, queue_capacity: int = 1, wait_seconds: float = 60.0):
        if not 0 <= queue_capacity <= 16 or not 0 < wait_seconds <= 900:
            raise ValueError("embedding_queue_configuration_invalid")
        self.path = directory / "model-execution.lock"
        self.queue_capacity = queue_capacity
        self.wait_seconds = wait_seconds
        self._slots = threading.BoundedSemaphore(queue_capacity + 1)
        self._mutex = threading.Lock()
        self._active = 0
        self._waiting = 0
        self._accepted = 0
        self._rejected = 0
        self._failed = 0
        self._timed_out = 0
        self._cancelled = 0

    def acquire(self) -> ExecutionLease:
        if not self._slots.acquire(blocking=False):
            with self._mutex:
                self._rejected += 1
            raise AdmissionRejected("embedding_queue_full")
        started = time.monotonic()
        with self._mutex:
            self._waiting += 1
        fd: int | None = None
        try:
            fd = _open_lock(self.path)
            deadline = started + self.wait_seconds
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        with self._mutex:
                            self._rejected += 1
                        raise AdmissionRejected("embedding_queue_wait_timeout") from None
                    time.sleep(0.025)
            with self._mutex:
                self._waiting -= 1
                self._active += 1
                self._accepted += 1
            return ExecutionLease(self, fd, time.monotonic() - started)
        except BaseException:
            if fd is not None:
                os.close(fd)
            with self._mutex:
                if self._waiting:
                    self._waiting -= 1
            self._slots.release()
            raise

    def _release_slot(self) -> None:
        with self._mutex:
            self._active -= 1
        self._slots.release()

    def snapshot(self) -> dict[str, int]:
        with self._mutex:
            return {
                "active_model_operations": self._active,
                "queue_depth": self._waiting,
                "queue_capacity": self.queue_capacity,
                "accepted_operations": self._accepted,
                "rejected_operations": self._rejected,
                "failed_operations": self._failed,
                "timed_out_operations": self._timed_out,
                "cancelled_operations": self._cancelled,
            }

    def record_failure(self, *, timed_out: bool = False, cancelled: bool = False) -> None:
        with self._mutex:
            self._failed += 1
            self._timed_out += int(timed_out)
            self._cancelled += int(cancelled)


@contextmanager
def execution_slot(admission: ExecutionAdmission) -> Iterator[ExecutionLease]:
    lease = admission.acquire()
    try:
        yield lease
    finally:
        lease.close()
