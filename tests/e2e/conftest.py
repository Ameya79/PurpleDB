"""Global pytest configuration and fixtures for PurpleDB E2E tests."""

from __future__ import annotations

import gc
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Generator, List, Optional, Tuple

import pytest

# Ensure bindings/python is in sys.path before root directory to prevent namespace collisions
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
PYTHON_BINDINGS_DIR = REPO_ROOT / "bindings" / "python"
if str(PYTHON_BINDINGS_DIR) not in sys.path:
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

        # Wait for LOCKED signal with timeout
        start = time.time()
        ready = False
        while time.time() - start < 10.0:
            if proc.stdout and proc.poll() is None:
                line = proc.stdout.readline()
                if "LOCKED" in line:
                    ready = True
                    break
            time.sleep(0.05)

        if not ready and proc.poll() is not None:
            stdout, stderr = proc.communicate()
            raise RuntimeError(f"Locking process failed to start: {stderr}")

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
    """Spawns an active writer subprocess continuously indexing data to test crash recovery."""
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
            "sys.stdout.write('WRITER_READY\\n')\n"
            "sys.stdout.flush()\n"
            "vid = 0\n"
            "while True:\n"
            "    db.add_synthetic_video(f'crash_vid_{vid}', count=5)\n"
            "    vid += 1\n"
            "    time.sleep(0.01)\n"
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

        start = time.time()
        ready = False
        while time.time() - start < 10.0:
            if proc.stdout and proc.poll() is None:
                line = proc.stdout.readline()
                if "WRITER_READY" in line:
                    ready = True
                    break
            time.sleep(0.05)

        if not ready and proc.poll() is not None:
            stdout, stderr = proc.communicate()
            raise RuntimeError(f"Writer process failed: {stderr}")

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
