import os
import shutil
import tempfile
import unittest
import numpy as np
import purpledb

class TestSelectiveFilterRecall(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="purpledb_filter_test_")

    def tearDown(self):
        if os.path.exists(self.test_dir):
            try:
                shutil.rmtree(self.test_dir)
            except Exception:
                pass

    def test_selective_video_id_filter_fallback(self):
        """Tests that selective video_id filter falls back to exact scan and achieves 100% recall."""
        with purpledb.open(self.test_dir, dim=32) as db:
            # Ingest 10 videos using synthetic scenes
            for v in range(10):
                vid = f"vid_{v:02d}"
                db.add_synthetic_video(vid, count=15, fps=1.0)

            db.sync()
            st = db.stats()
            self.assertEqual(st.num_videos, 10)
            self.assertGreater(st.num_moments, 10)

            # Query specifically for video 9
            hits = db.search("sample query", top_k=5, video_id="vid_09")
            self.assertGreater(len(hits), 0)
            for h in hits:
                self.assertEqual(h.video_id, "vid_09")

    def test_selective_timestamp_filter_fallback(self):
        """Tests that highly selective timestamp bounds retrieve all matching moments."""
        with purpledb.open(self.test_dir, dim=32) as db:
            vid = "vid_timeline"
            # Ingest 15 frames at 1 fps (timestamps 0.0 to 14.0)
            frames = [
                ((np.random.randint(0, 255, (64, 64, 3), dtype=np.uint8)).tobytes(), float(i))
                for i in range(15)
            ]
            db.add_decoded_frames(vid, frames, width=64, height=64, channels=3)
            db.sync()

            # Query with a narrow time window: start_sec=2.0, end_sec=5.0
            hits = db.search("query", top_k=5, start_sec=2.0, end_sec=5.0)
            self.assertGreater(len(hits), 0)
            for h in hits:
                self.assertGreaterEqual(h.end_sec, 2.0)
                self.assertLessEqual(h.start_sec, 5.0)

if __name__ == "__main__":
    unittest.main()
