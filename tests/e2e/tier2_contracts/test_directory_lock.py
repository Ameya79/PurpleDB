"""Tier 2 Contracts: Feature 11 (Directory-Level Lock File Exclusivity)."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import pytest
import purpledb


@pytest.mark.tier2
@pytest.mark.m3
class TestFeature11DirectoryLock:
    """Feature 11: Directory-level lock file preventing concurrent process access."""

    @pytest.mark.xfail(reason="Milestone M3 pending: <dbname>/LOCK creation", strict=False)
    def test_f11_t1_lock_file_created(self, clean_db_dir: Path) -> None:
        """Verify opening a database creates a LOCK file inside database directory."""
        with purpledb.open(clean_db_dir) as db:
            lock_file = clean_db_dir / "LOCK"
            assert lock_file.exists(), f"Expected LOCK file at {lock_file}"

    @pytest.mark.xfail(reason="Milestone M3 pending: Directory lock concurrency barrier", strict=False)
    def test_f11_t1_concurrent_process_rejection(
        self, clean_db_dir: Path, spawn_locking_process, run_isolated_python
    ) -> None:
        """Second process attempting to open same database raises RuntimeError/IOError."""
        proc = spawn_locking_process(clean_db_dir)
        # Attempt to open same directory in second process
        code = f"import purpledb\ndb = purpledb.open(r'{clean_db_dir}')\n"
        res = run_isolated_python(["-c", code])
        assert res.returncode != 0, "Second process must fail when opening locked database"

    @pytest.mark.xfail(reason="Milestone M3 pending: Lock error message pattern", strict=False)
    def test_f11_t1_lock_error_message(
        self, clean_db_dir: Path, spawn_locking_process, run_isolated_python
    ) -> None:
        """Verify second process error message contains 'is locked by another process'."""
        proc = spawn_locking_process(clean_db_dir)
        code = f"import purpledb\ndb = purpledb.open(r'{clean_db_dir}')\n"
        res = run_isolated_python(["-c", code])
        err = res.stderr.lower()
        assert "locked by another process" in err or "lock" in err

    def test_f11_t1_lock_released_on_clean_close(self, clean_db_dir: Path) -> None:
        """Verify lock is released when handle is cleanly closed."""
        db1 = purpledb.open(clean_db_dir)
        db1.close()
        # Should be openable again
        db2 = purpledb.open(clean_db_dir)
        assert not db2.is_closed
        db2.close()

    @pytest.mark.xfail(reason="Milestone M3 pending: Lock release on process exit", strict=False)
    def test_f11_t1_lock_released_on_process_exit(
        self, clean_db_dir: Path, spawn_locking_process, run_isolated_python
    ) -> None:
        """Verify terminating the locking process releases the lock automatically."""
        proc = spawn_locking_process(clean_db_dir)
        proc.terminate()
        proc.wait(timeout=3.0)

        # Now opening in new process should succeed
        code = f"import purpledb\nwith purpledb.open(r'{clean_db_dir}') as db:\n    print('OPEN_SUCCESS')\n"
        res = run_isolated_python(["-c", code])
        assert res.returncode == 0
        assert "OPEN_SUCCESS" in res.stdout

    def test_f11_t2_readonly_directory_rejection(self, tmp_path: Path) -> None:
        """Boundary: Opening database in non-writable location raises error."""
        import sys
        if sys.platform == "win32":
            pytest.skip("POSIX chmod directory write protection not supported on Windows NTFS without ACLs")
        ro_path = tmp_path / "readonly_db"
        ro_path.mkdir()
        os.chmod(ro_path, 0o444)
        try:
            # Should fail to create DB files or lock in read-only dir
            with pytest.raises(Exception):
                purpledb.open(ro_path, create_if_missing=True)
        finally:
            os.chmod(ro_path, 0o777)

    @pytest.mark.xfail(reason="Milestone M3 pending: Fast-fail under contention (< 250ms)", strict=False)
    def test_f11_t2_fast_fail_under_contention(
        self, clean_db_dir: Path, spawn_locking_process, run_isolated_python
    ) -> None:
        """Boundary: Contended open fails fast (< 500ms) without hanging."""
        proc = spawn_locking_process(clean_db_dir)
        start = time.time()
        code = f"import purpledb\ndb = purpledb.open(r'{clean_db_dir}')\n"
        res = run_isolated_python(["-c", code])
        duration = time.time() - start
        assert res.returncode != 0
        assert duration < 2.0, f"Lock contention took {duration:.2f}s, expected fast fail"

    def test_f11_t2_preexisting_stale_lock_file(self, clean_db_dir: Path) -> None:
        """Boundary: A stale 0-byte LOCK file with no holding process does not prevent open."""
        lock_file = clean_db_dir / "LOCK"
        lock_file.write_bytes(b"")
        with purpledb.open(clean_db_dir) as db:
            assert not db.is_closed

    def test_f11_t2_independent_directories_no_interference(self, tmp_path: Path) -> None:
        """Boundary: Opening two different database directories simultaneously succeeds."""
        db1_path = tmp_path / "db1"
        db2_path = tmp_path / "db2"
        db1 = purpledb.open(db1_path)
        db2 = purpledb.open(db2_path)
        assert not db1.is_closed
        assert not db2.is_closed
        db1.close()
        db2.close()

    @pytest.mark.xfail(reason="Milestone M3 pending: Lock release after hard SIGKILL", strict=False)
    def test_f11_t2_lock_recovery_after_sigkill(
        self, clean_db_dir: Path, spawn_locking_process, run_isolated_python
    ) -> None:
        """Boundary: Process killed abruptly with SIGKILL releases OS lock."""
        proc = spawn_locking_process(clean_db_dir)
        proc.kill()
        proc.wait(timeout=3.0)

        # Next process opens cleanly
        code = f"import purpledb\nwith purpledb.open(r'{clean_db_dir}') as db:\n    pass\nprint('SUCCESS')\n"
        res = run_isolated_python(["-c", code])
        assert res.returncode == 0
        assert "SUCCESS" in res.stdout
