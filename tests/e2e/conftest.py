"""Global pytest configuration and fixtures for PurpleDB E2E tests."""

from __future__ import annotations

import gc
import importlib.util
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Generator, List, Optional, Tuple

import pytest

# Prefer in-place builds when present; otherwise avoid shadowing compiled wheel/site-packages installs.
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
PYTHON_BINDINGS_DIR = REPO_ROOT / "bindings" / "python"
_has_inplace_ext = any((PYTHON_BINDINGS_DIR / "purpledb").glob("_purpledb*"))
_has_installed_ext = False
try:
    _has_installed_ext = importlib.util.find_spec("purpledb._purpledb") is not None
except Exception:
    _has_installed_ext = False
if str(PYTHON_BINDINGS_DIR) not in sys.path and (_has_inplace_ext or not _has_installed_ext):
    sys.path.insert(0, str(PYTHON_BINDINGS_DIR))


def remove_dir_with_retries(path: Path, max_attempts: int = 5, delay: float = 0.2) -> None:
    """Robust directory removal for Windows file systems with retry loops and backoff."""
    if not path.exists():
        return
    gc.collect()
    for attempt in range(max_attempts):
        try:
            shutil.rmtree(path)
            return
        except OSError:
            time.sleep(delay * (2 ** attempt))
            gc.collect()
    # Final best-effort attempt
    try:
        shutil.rmtree(path, ignore_errors=True)
    except Exception:
        pass


def wait_for_process_signal(proc: subprocess.Popen, signal: str, timeout: float = 10.0) -> None:
    """Waits for child process to emit a handshake signal using a non-blocking background reader.

    Cross-platform safe (Windows NTFS pipes and POSIX). Enforces a strict timeout even if the
    child process blocks or deadlocks prior to emitting output.
    """
    out_q: queue.Queue[str] = queue.Queue()

    def _reader() -> None:
        try:
            if proc.stdout is not None:
                for line in iter(proc.stdout.readline, ""):
                    out_q.put(line)
                    if signal in line:
                        break
        except Exception:
            pass

    reader_thread = threading.Thread(target=_reader, daemon=True)
    reader_thread.start()

    deadline = time.time() + timeout
    ready = False
    while time.time() < deadline:
        if proc.poll() is not None:
            # Child exited; drain remaining lines in queue
            while not out_q.empty():
                if signal in out_q.get_nowait():
                    ready = True
                    break
            break

        remaining = deadline - time.time()
        try:
            line = out_q.get(timeout=min(0.05, max(0.01, remaining)))
            if signal in line:
                ready = True
                break
        except queue.Empty:
            continue

    if not ready:
        if proc.poll() is None:
            proc.kill()
            try:
                stdout, stderr = proc.communicate(timeout=2.0)
            except Exception:
                stdout, stderr = "", ""
            raise TimeoutError(
                f"Child process (PID {proc.pid}) timed out after {timeout}s waiting for signal '{signal}'.\n"
                f"Stdout: {stdout}\nStderr: {stderr}"
            )
        else:
            stdout, stderr = proc.communicate()
            raise RuntimeError(
                f"Child process (PID {proc.pid}) exited prematurely with code {proc.returncode} before signal '{signal}'.\n"
                f"Stdout: {stdout}\nStderr: {stderr}"
            )


@pytest.fixture(scope="session")
def repo_root() -> Path:
    """Returns the absolute Path to the PurpleDB repository root."""
    return REPO_ROOT


@pytest.fixture
def clean_db_dir(tmp_path: Path) -> Generator[Path, None, None]:
    """Provides a fresh, isolated database directory with Windows-safe cleanup."""
    db_path = tmp_path / "test_purpledb"
    db_path.mkdir(parents=True, exist_ok=True)
    yield db_path
    gc.collect()
    remove_dir_with_retries(db_path)


@pytest.fixture
def run_isolated_python(repo_root: Path) -> Callable[..., subprocess.CompletedProcess]:
    """Helper to run Python in an isolated subprocess with correct PYTHONPATH."""

    def _runner(
        args: List[str],
        cwd: Optional[Path] = None,
        env_extra: Optional[dict[str, str]] = None,
        timeout: float = 60.0,
    ) -> subprocess.CompletedProcess:
        env = os.environ.copy()
        bindings_path = str(repo_root / "bindings" / "python")
        existing_pythonpath = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            f"{bindings_path}{os.pathsep}{existing_pythonpath}"
            if existing_pythonpath
            else bindings_path
        )
        if env_extra:
            env.update(env_extra)

        cmd = [sys.executable] + args
        return subprocess.run(
            cmd,
            cwd=str(cwd or repo_root),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    return _runner


@pytest.fixture
def spawn_locking_process(run_isolated_python: Callable[..., subprocess.CompletedProcess], repo_root: Path):
    """Factory fixture to spawn a child process holding an open database handle."""
    processes: List[subprocess.Popen] = []

    def _spawn(db_path: Path) -> subprocess.Popen:
        env = os.environ.copy()
        bindings_path = str(repo_root / "bindings" / "python")
        existing_pythonpath = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            f"{bindings_path}{os.pathsep}{existing_pythonpath}"
            if existing_pythonpath
            else bindings_path
        )

        code = (
            "import sys, time, purpledb\n"
            f"db = purpledb.open(r'{db_path}')\n"
            "sys.stdout.write('LOCKED\\n')\n"
            "sys.stdout.flush()\n"
            "while True:\n"
            "    time.sleep(0.1)\n"
        )

        proc = subprocess.Popen(
            [sys.executable, "-c", code],
            cwd=str(repo_root),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        processes.append(proc)

        # Wait for LOCKED signal using non-blocking threaded queue reader
        wait_for_process_signal(proc, "LOCKED", timeout=10.0)

        return proc

    yield _spawn

    # Teardown: terminate all spawned locking processes
    for p in processes:
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                p.kill()


@pytest.fixture
def spawn_crashing_writer(repo_root: Path):
    """Spawns an active writer or deleter subprocess to test crash recovery."""
    processes: List[subprocess.Popen] = []

    def _spawn(db_path: Path, mode: str = "writer") -> subprocess.Popen:
        env = os.environ.copy()
        bindings_path = str(repo_root / "bindings" / "python")
        existing_pythonpath = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            f"{bindings_path}{os.pathsep}{existing_pythonpath}"
            if existing_pythonpath
            else bindings_path
        )

        if mode == "deleter":
            code = (
                "import sys, time, purpledb\n"
                f"db = purpledb.open(r'{db_path}')\n"
                "idx = 0\n"
                "while True:\n"
                "    db.delete_video(f'churn_vid_{idx}')\n"
                "    sys.stdout.write(f'DELETED_{idx}\\n')\n"
                "    sys.stdout.flush()\n"
                "    idx += 1\n"
                "    time.sleep(0.02)\n"
            )
            handshake_signal = "DELETED_0"
        else:
            code = (
                "import sys, time, purpledb\n"
                f"db = purpledb.open(r'{db_path}')\n"
                "sys.stdout.write('WRITER_READY\\n')\n"
                "sys.stdout.flush()\n"
                "vid = 0\n"
                "while True:\n"
                "    db.add_synthetic_video(f'crash_vid_{vid}', count=5)\n"
                "    vid += 1\n"
                "    time.sleep(0.01)\n"
            )
            handshake_signal = "WRITER_READY"

        proc = subprocess.Popen(
            [sys.executable, "-c", code],
            cwd=str(repo_root),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        processes.append(proc)

        # Wait for handshake signal using non-blocking threaded queue reader
        wait_for_process_signal(proc, handshake_signal, timeout=10.0)

        return proc

    yield _spawn

    for p in processes:
        if p.poll() is None:
            p.kill()
            try:
                p.wait(timeout=2.0)
            except Exception:
                pass


@pytest.fixture
def mock_image_rgb() -> Tuple[bytes, int, int, int]:
    """Returns sample 224x224x3 RGB image bytes and dimensions."""
    width, height, channels = 224, 224, 3
    # Synthetic gradient pattern
    data = bytearray(width * height * channels)
    for y in range(height):
        for x in range(width):
            idx = (y * width + x) * channels
            data[idx] = (x + y) % 256
            data[idx + 1] = (x * 2) % 256
            data[idx + 2] = (y * 2) % 256
    return bytes(data), width, height, channels
