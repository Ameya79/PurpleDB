import os
import shutil
import tempfile
import unittest
import purpledb

class TestDeleteChurnAndVacuum(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="purpledb_churn_test_")

    def tearDown(self):
        if os.path.exists(self.test_dir):
            try:
                shutil.rmtree(self.test_dir)
            except Exception:
                pass

    def test_heavy_delete_churn_and_vacuum(self):
        """Test deleting 50% of videos, vacuuming, and asserting search recall & compaction."""
        with purpledb.open(self.test_dir, dim=32) as db:
            num_videos = 10
            for i in range(num_videos):
                vid = f"churn_vid_{i:02d}"
                db.add_synthetic_video(vid, count=12, fps=1.0)
            db.sync()

            initial_stats = db.stats()
            self.assertEqual(initial_stats.num_videos, 10)
            self.assertGreater(initial_stats.num_moments, 0)
            initial_moments = initial_stats.num_moments

            # Delete 50% of videos (even indices: 0, 2, 4, 6, 8)
            deleted_vids = {f"churn_vid_{i:02d}" for i in range(0, num_videos, 2)}
            kept_vids = {f"churn_vid_{i:02d}" for i in range(1, num_videos, 2)}

            for vid in deleted_vids:
                db.delete_video(vid)

            # Explicitly trigger vacuum to rebuild HNSW graph without tombstones and compact LSM
            db.vacuum()
            db.sync()

            post_vacuum_stats = db.stats()
            self.assertEqual(post_vacuum_stats.num_videos, 5)
            self.assertLess(post_vacuum_stats.num_moments, initial_moments)

            # Assert deleted videos never appear in search results
            hits = db.search("scene search test", top_k=20)
            self.assertGreater(len(hits), 0)
            for hit in hits:
                self.assertNotIn(hit.video_id, deleted_vids)
                self.assertIn(hit.video_id, kept_vids)

            # Search specifically with filter for each kept video
            for vid in kept_vids:
                v_hits = db.search("scene query", top_k=5, video_id=vid)
                self.assertGreater(len(v_hits), 0)
                for h in v_hits:
                    self.assertEqual(h.video_id, vid)

if __name__ == "__main__":
    unittest.main()
