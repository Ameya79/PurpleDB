import os
import signal
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import purpledb

_WORKER_SCRIPT = """
import os
import sys
import time
import purpledb

db_path = sys.argv[1]
db = purpledb.open(db_path, dim=16)

for i in range(100):
    db.add_synthetic_video(f"crash_vid_{i:03d}", count=5, fps=1.0)
    db.sync()
    print(f"WRITTEN:{os.getpid()}:{i}", flush=True)
    time.sleep(0.01)

db.close()
"""

class TestCrashRecovery(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="purpledb_crash_test_")

    def tearDown(self):
        if os.path.exists(self.test_dir):
            try:
                shutil.rmtree(self.test_dir)
            except Exception:
                pass

    def test_random_kill_recovery_loop(self):
        """Spawns subprocesses writing data, abruptly kills them mid-flight, and asserts safe recovery."""
        for cycle in range(5):
            proc = subprocess.Popen(
                [sys.executable, "-c", _WORKER_SCRIPT, self.test_dir],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )

            # Wait until at least one write has been committed to disk
            written_any = False
            for _ in range(50):
                line = proc.stdout.readline()
                if "WRITTEN:" in line:
                    written_any = True
                    break
                time.sleep(0.02)

            self.assertTrue(written_any, f"Worker process failed to write on cycle {cycle}")

            # Kill process ungracefully mid-flight
            worker_pid = int(line.strip().split(":")[1])
            os.kill(worker_pid, signal.SIGTERM if os.name == "nt" else signal.SIGKILL)
            proc.wait(timeout=5)

            # Reopen database post-crash: assert no corruption, lock acquired, and valid query engine
            with purpledb.open(self.test_dir, dim=16) as db:
                st = db.stats()
                self.assertGreater(st.num_videos, 0)
                self.assertGreater(st.num_moments, 0)

                # Query database to assert vector index and metadata are intact
                hits = db.search("recovery test query", top_k=5)
                self.assertGreater(len(hits), 0)

                # Assert database is still fully writable post-crash
                post_vid = f"post_crash_{cycle}"
                db.add_synthetic_video(post_vid, count=5, fps=1.0)
                db.sync()

                post_hits = db.search("post crash", top_k=5, video_id=post_vid)
                self.assertGreater(len(post_hits), 0)
                for h in post_hits:
                    self.assertEqual(h.video_id, post_vid)

if __name__ == "__main__":
    unittest.main()
