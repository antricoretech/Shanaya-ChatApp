from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

from shanaya_embedding_worker.admission import (
    AdmissionRejected,
    ExecutionAdmission,
    ServiceAlreadyRunning,
    ServiceLock,
    execution_slot,
)
from shanaya_embedding_worker.supervisor import supervise


def test_local_queue_is_bounded_and_releases_after_exception(tmp_path):
    admission = ExecutionAdmission(tmp_path, queue_capacity=0)
    lease = admission.acquire()
    with pytest.raises(AdmissionRejected, match="queue_full"):
        admission.acquire()
    lease.close()
    assert admission.snapshot()["active_model_operations"] == 0
    assert admission.snapshot()["rejected_operations"] == 1
    with pytest.raises(RuntimeError):
        with execution_slot(admission):
            raise RuntimeError("fixture")
    assert admission.snapshot()["active_model_operations"] == 0


def test_os_lock_serializes_physical_calls_across_processes(tmp_path):
    directory = tmp_path / "locks"
    directory.mkdir(mode=0o700)
    marker = tmp_path / "child-entered"
    parent_admission = ExecutionAdmission(directory, queue_capacity=0)
    parent_lease = parent_admission.acquire()
    child = r'''from pathlib import Path
import sys,time
from shanaya_embedding_worker.admission import ExecutionAdmission
a=ExecutionAdmission(Path(sys.argv[1]),queue_capacity=0,wait_seconds=5)
l=a.acquire()
Path(sys.argv[2]).write_text("entered")
time.sleep(.1)
l.close()
'''
    process = subprocess.Popen([sys.executable, "-c", child, str(directory), str(marker)])
    try:
        time.sleep(0.2)
        assert not marker.exists(), "second process entered while first held physical slot"
    finally:
        parent_lease.close()
    assert process.wait(timeout=5) == 0
    assert marker.read_text() == "entered"


def test_hard_process_death_releases_execution_and_service_locks(tmp_path):
    directory = tmp_path / "locks"
    directory.mkdir(mode=0o700)
    child = r'''import os,sys
from pathlib import Path
from shanaya_embedding_worker.admission import ExecutionAdmission,ServiceLock
d=Path(sys.argv[1]); s=ServiceLock(d); s.acquire()
a=ExecutionAdmission(d,queue_capacity=0); a.acquire()
os._exit(0)
'''
    process = subprocess.run([sys.executable, "-c", child, str(directory)], timeout=5)
    assert process.returncode == 0
    service = ServiceLock(directory)
    service.acquire()
    admission = ExecutionAdmission(directory, queue_capacity=0)
    lease = admission.acquire()
    lease.close()
    service.close()


def test_service_lock_refuses_second_model_process(tmp_path):
    directory = tmp_path / "locks"
    directory.mkdir(mode=0o700)
    first = ServiceLock(directory)
    first.acquire()
    try:
        second = ServiceLock(directory)
        with pytest.raises(ServiceAlreadyRunning):
            second.acquire()
    finally:
        first.close()
    second = ServiceLock(directory)
    second.acquire()
    second.close()


def test_supervisor_restarts_fail_stopped_worker_without_overlap(tmp_path):
    marker = tmp_path / "started"
    child = r'''from pathlib import Path
import sys
p=Path(sys.argv[1])
if not p.exists():
 p.write_text("first")
 raise SystemExit(75)
p.write_text(p.read_text()+",restart")
'''
    result = supervise([sys.executable, "-c", child, str(marker)], restart_delay_seconds=0.01)
    assert result == 0
    assert marker.read_text() == "first,restart"


def test_supervisor_forwards_terminal_signal_once(tmp_path):
    marker = tmp_path / "forwarded-signal"
    child = r'''import signal,sys,time
from pathlib import Path
Path(sys.argv[1]+".ready").write_text("ready")
def stop(_signum,_frame):
 Path(sys.argv[1]).write_text("stopped")
 raise SystemExit(0)
signal.signal(signal.SIGINT,stop)
while True: time.sleep(.1)
'''
    supervisor = subprocess.Popen(
        [sys.executable, "-c",
         "from shanaya_embedding_worker.supervisor import supervise; import sys; raise SystemExit(supervise([sys.executable, '-c', sys.argv[1], sys.argv[2]]))",
         child, str(marker)],
        env={**os.environ, "PYTHONPATH": str(Path(__file__).parents[1] / "src")},
    )
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and not Path(str(marker) + ".ready").exists():
        time.sleep(.01)
    assert Path(str(marker) + ".ready").exists(), "supervised worker did not start"
    supervisor.send_signal(signal.SIGINT)
    assert supervisor.wait(timeout=5) == 0
    assert marker.read_text() == "stopped"


def test_disconnected_model_request_fail_stops_process_and_releases_lock(tmp_path):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    lock_dir = tmp_path / "service-locks"
    marker = tmp_path / "inference-started"
    child = r'''import os,time
from pathlib import Path
import uvicorn
from shanaya_embedding_worker.app import create_app
from shanaya_embedding_worker.runtime import EmbeddingResult
class SlowRuntime:
 device="cpu"; version="fixture"; fingerprint_sha256="f"*64; identity={"dimensions":1024}
 def embed_query(self,text):
  Path(os.environ["TASK0064_MARKER"]).write_text("started")
  time.sleep(60)
  return EmbeddingResult(((1.0,)+(0.0,)*1023,),0.1,(1,))
 def embed_documents(self,texts): raise AssertionError("not_used")
uvicorn.run(create_app(SlowRuntime(),terminate_on_disconnect=True),host="127.0.0.1",port=int(os.environ["TASK0064_PORT"]),log_level="critical")
'''
    env = {**os.environ, "SHANAYA_EMBED_LOCK_DIR": str(lock_dir),
           "TASK0064_MARKER": str(marker), "TASK0064_PORT": str(port)}
    process = subprocess.Popen([sys.executable, "-c", child], env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 15
        healthy = False
        while time.monotonic() < deadline and process.poll() is None:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=0.3) as response:
                    healthy = response.status == 200
                if healthy:
                    break
            except OSError:
                time.sleep(0.1)
        assert healthy, "synthetic embedding service did not become ready"

        async def cancel_request():
            import httpx
            async with httpx.AsyncClient(timeout=10) as client:
                request = asyncio.create_task(client.post(
                    f"http://127.0.0.1:{port}/embed/query", json={"text": "synthetic"}
                ))
                marker_deadline = time.monotonic() + 5
                while time.monotonic() < marker_deadline and not marker.exists():
                    await asyncio.sleep(0.02)
                assert marker.exists(), "inference entry was not reached"
                request.cancel()
                try:
                    await request
                except asyncio.CancelledError:
                    pass

        asyncio.run(cancel_request())
        assert process.wait(timeout=10) == 75
        admission = ExecutionAdmission(lock_dir, queue_capacity=0)
        lease = admission.acquire()
        lease.close()
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)


def test_operation_timeout_supervises_restart_and_releases_orphaned_execution(tmp_path):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    lock_dir = tmp_path / "supervised-locks"
    started = tmp_path / "first-operation.pid"
    completed = tmp_path / "restarted-operation.pid"
    server = r'''import os,time
from pathlib import Path
import uvicorn
import shanaya_embedding_worker.app as module
from shanaya_embedding_worker.runtime import EmbeddingResult
class ControlledRuntime:
 device="cpu"; version="fixture"; fingerprint_sha256="f"*64; identity={"dimensions":1024}
 def __init__(self,*_args): pass
 def embed_query(self,text):
  if not Path(os.environ["TASK0064_STARTED"]).exists():
   Path(os.environ["TASK0064_STARTED"]).write_text(str(os.getpid()))
   time.sleep(60)
  Path(os.environ["TASK0064_COMPLETED"]).write_text(str(os.getpid()))
  return EmbeddingResult(((1.0,)+(0.0,)*1023,),0.01,(1,))
 def embed_documents(self,texts): raise AssertionError("not_used")
module.QwenEmbeddingRuntime=ControlledRuntime
uvicorn.run(module.create_app(),host="127.0.0.1",port=int(os.environ["TASK0064_PORT"]),log_level="critical")
'''
    supervisor = r'''import sys
from shanaya_embedding_worker.supervisor import supervise
raise SystemExit(supervise([sys.executable,"-c",sys.argv[1]],max_restarts=2,restart_delay_seconds=0.02))
'''
    src = str(Path(__file__).parents[1] / "src")
    env = {
        **os.environ,
        "PYTHONPATH": src,
        "SHANAYA_EMBED_LOCK_DIR": str(lock_dir),
        "SHANAYA_EMBED_MAX_OPERATION_SECONDS": "0.2",
        "SHANAYA_MODEL_DIR": str(tmp_path / "synthetic-no-model-load"),
        "TASK0064_STARTED": str(started),
        "TASK0064_COMPLETED": str(completed),
        "TASK0064_PORT": str(port),
    }
    process = subprocess.Popen(
        [sys.executable, "-c", supervisor, server], env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    base_url = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and process.poll() is None:
            try:
                with urllib.request.urlopen(base_url + "/health", timeout=0.3) as response:
                    if response.status == 200:
                        break
            except OSError:
                time.sleep(0.05)
        else:
            pytest.fail("supervised embedding service did not become ready")

        async def timed_out_request():
            import httpx
            async with httpx.AsyncClient(timeout=10) as client:
                try:
                    await client.post(base_url + "/embed/query", json={"text": "synthetic"})
                except httpx.HTTPError:
                    pass

        asyncio.run(timed_out_request())
        assert started.exists(), "timed operation did not enter model call"
        first_pid = int(started.read_text())
        restarted = False
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and process.poll() is None:
            try:
                with urllib.request.urlopen(base_url + "/health", timeout=0.3) as response:
                    health = json.loads(response.read())
                if health["resources"]["supervisor_restart_count"] >= 1:
                    restarted = True
                    break
            except OSError:
                pass
            time.sleep(0.05)
        assert restarted, "supervisor did not restart the fail-stopped worker"
        with pytest.raises(ProcessLookupError):
            os.kill(first_pid, 0)
        with urllib.request.urlopen(base_url + "/health", timeout=2) as response:
            assert json.load(response)["ready"] is True

        async def complete_after_restart():
            import httpx
            async with httpx.AsyncClient(timeout=5) as client:
                return await client.post(base_url + "/embed/query", json={"text": "after restart"})

        response = asyncio.run(complete_after_restart())
        assert response.status_code == 200
        assert int(completed.read_text()) != first_pid
        execution = ExecutionAdmission(lock_dir, queue_capacity=0)
        lease = execution.acquire()
        lease.close()
    finally:
        if process.poll() is None:
            process.send_signal(signal.SIGTERM)
            process.wait(timeout=10)
    service = ServiceLock(lock_dir)
    service.acquire()
    service.close()
