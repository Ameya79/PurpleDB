import os
import shutil
import tempfile
import unittest
import purpledb

class TestDatabaseLock(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="purpledb_lock_test_")

    def tearDown(self):
        if os.path.exists(self.test_dir):
            try:
                shutil.rmtree(self.test_dir)
            except Exception:
                pass

    def test_concurrent_open_fails_fast(self):
        db1 = purpledb.open(self.test_dir, dim=16)
        self.assertFalse(db1.is_closed)

        # Second open on same directory must raise RuntimeError
        with self.assertRaises(RuntimeError) as ctx:
            purpledb.open(self.test_dir, dim=16)
        self.assertIn("locked", str(ctx.exception).lower())

        # Closing db1 releases the lock
        db1.close()
        self.assertTrue(db1.is_closed)

        # Second open now succeeds
        db2 = purpledb.open(self.test_dir, dim=16)
        self.assertFalse(db2.is_closed)
        db2.close()

    def test_lock_released_on_subprocess_crash(self):
        import subprocess
        import sys
        import time

        code = (
            "import purpledb, time; "
            f"db = purpledb.open(r'{self.test_dir}', dim=16); "
            "print('LOCKED', flush=True); "
            "time.sleep(30)"
        )
        proc = subprocess.Popen(
            [sys.executable, "-c", code],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )

        try:
            line = proc.stdout.readline()
            self.assertIn("LOCKED", line)

            # While child holds the lock, parent open must fail
            with self.assertRaises(RuntimeError):
                purpledb.open(self.test_dir, dim=16)

            # Abruptly kill the child process (simulating ungraceful crash)
            proc.kill()
            proc.wait(timeout=5)

            # Lock must now be re-acquirable by parent
            db = purpledb.open(self.test_dir, dim=16)
            self.assertFalse(db.is_closed)
            db.close()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()

if __name__ == "__main__":
    unittest.main()
