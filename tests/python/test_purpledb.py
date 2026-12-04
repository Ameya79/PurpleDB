import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

# Prefer installed package; fallback to in-tree bindings if running uninstalled
try:
    import purpledb
    from purpledb import _purpledb  # verify binary extension is available
except (ModuleNotFoundError, ImportError):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "bindings" / "python"))
    import purpledb


class TestPurpleDB(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="purpledb_test_")

    def tearDown(self):
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_delete_preserves_other_videos_with_shared_prefix(self):
        with purpledb.open(self.temp_dir, dim=32) as db:
            for name in ("clip", "clip:part"):
                db.add_synthetic_video(name, count=1)
            db.delete_video("clip")
        with purpledb.open(self.temp_dir, dim=32) as db:
            self.assertEqual([h.video_id for h in db.search("part")], ["clip:part"])

    def test_strided_image_buffer(self):
        pixels = bytes(range(24))
        with purpledb.open(self.temp_dir, dim=32) as db:
            view = memoryview(pixels)[::2]
            db.add_decoded_frames("strided", [(view, 0.0)], 2, 2)
            hits = db.search_by_image(view, 2, 2)
            self.assertEqual([h.video_id for h in hits], ["strided"])
            self.assertEqual(hits[0].score, db.search_by_image(bytes(view), 2, 2)[0].score)

    def test_open_close_lifecycle(self):
        db = purpledb.open(self.temp_dir, dim=32)
        self.assertFalse(db.is_closed)
        db.close()
        self.assertTrue(db.is_closed)

        # Context manager test
        with purpledb.open(self.temp_dir, dim=32) as ctx_db:
            self.assertFalse(ctx_db.is_closed)
        self.assertTrue(ctx_db.is_closed)

    def test_add_and_search_moments(self):
        with purpledb.open(self.temp_dir, dim=32) as db:
            moments_count = db.add_synthetic_video("vid_sunset", count=15, fps=1.0)
            self.assertGreater(moments_count, 0)

            hits = db.search("golden sunset at the beach", top_k=5)
            self.assertGreater(len(hits), 0)
            self.assertLessEqual(len(hits), 5)

            hit = hits[0]
            self.assertEqual(hit.video_id, "vid_sunset")
            self.assertGreaterEqual(hit.start_sec, 0.0)
            self.assertGreater(hit.end_sec, hit.start_sec)
            self.assertEqual(hit.duration, hit.end_sec - hit.start_sec)
            self.assertIsInstance(hit.score, float)

            # Test dict conversion and string representation
            d = hit.to_dict()
            self.assertEqual(d["video_id"], "vid_sunset")
            self.assertEqual(d["duration"], hit.duration)
            self.assertIn("MomentHit", repr(hit))

    def test_temporal_and_video_filters(self):
        with purpledb.open(self.temp_dir, dim=32) as db:
            db.add_synthetic_video("vid_forest", count=12, fps=1.0)
            db.add_synthetic_video("vid_desert", count=12, fps=1.0)

            # Restrict to vid_forest
            forest_hits = db.search("tall green pine trees", top_k=10, video_id="vid_forest")
            for h in forest_hits:
                self.assertEqual(h.video_id, "vid_forest")

            # Temporal filtering
            windowed_hits = db.search(
                "dune sand wind",
                top_k=10,
                video_id="vid_desert",
                start_sec=2.0,
                end_sec=6.0,
            )
            for h in windowed_hits:
                self.assertEqual(h.video_id, "vid_desert")
                self.assertTrue(h.start_sec <= 6.0 and h.end_sec >= 2.0)

    def test_visual_search_by_image(self):
        with purpledb.open(self.temp_dir, dim=32) as db:
            db.add_synthetic_video("vid_visual", count=8, fps=1.0)

            # 224x224 RGB image buffer
            width, height, channels = 224, 224, 3
            synthetic_rgb = bytes([100] * (width * height * channels))

            hits = db.search_by_image(synthetic_rgb, width=width, height=height, channels=channels, top_k=3)
            self.assertGreater(len(hits), 0)
            self.assertLessEqual(len(hits), 3)
            for h in hits:
                self.assertEqual(h.video_id, "vid_visual")

    def test_stats_and_delete_cascade(self):
        with purpledb.open(self.temp_dir, dim=32) as db:
            db.add_synthetic_video("vid_temp", count=10, fps=1.0)

            st = db.stats()
            self.assertEqual(st.num_videos, 1)
            self.assertGreater(st.num_moments, 0)
            self.assertGreater(st.num_vectors, 0)
            self.assertIn("DatabaseStats", repr(st))
            self.assertEqual(st.to_dict()["num_videos"], 1)

            # Cascade delete
            db.delete_video("vid_temp")
            st_after = db.stats()
            self.assertEqual(st_after.num_videos, 0)
            self.assertEqual(st_after.num_moments, 0)
            self.assertEqual(st_after.num_vectors, 0)

            # Ensure queries return 0 hits for deleted video
            hits = db.search("temp moment", top_k=5, video_id="vid_temp")
            self.assertEqual(len(hits), 0)

    def test_concurrent_readers_during_ingest(self):
        with purpledb.open(self.temp_dir, dim=32) as db:
            db.add_synthetic_video("seed_video", count=10, fps=1.0)

            stop_event = threading.Event()
            read_count = [0]
            errors = []

            def reader_worker():
                while not stop_event.is_set():
                    try:
                        hits = db.search("scene query", top_k=3)
                        read_count[0] += 1
                    except Exception as exc:
                        errors.append(exc)
                    time.sleep(0.001)

            threads = [threading.Thread(target=reader_worker) for _ in range(4)]
            for t in threads:
                t.start()

            # Concurrent video ingestion in main thread
            for i in range(4):
                db.add_synthetic_video(f"stream_vid_{i}", count=5, fps=1.0)
                time.sleep(0.005)

            stop_event.set()
            for t in threads:
                t.join()

            self.assertEqual(len(errors), 0, f"Concurrent reader errors: {errors}")
            self.assertGreater(read_count[0], 0)

    def test_error_handling(self):
        db = purpledb.open(self.temp_dir, dim=32)
        db.close()

        # Calling methods on closed database raises RuntimeError
        with self.assertRaises(RuntimeError):
            db.search("query")

        with self.assertRaises(RuntimeError):
            db.stats()

        # Invalid buffer size raises ValueError
        with purpledb.open(self.temp_dir, dim=32) as db2:
            tiny_buffer = bytes([0] * 10)
            with self.assertRaises(ValueError):
                db2.search_by_image(tiny_buffer, width=224, height=224, channels=3)

    def test_readme_filter_dict_and_high_level_image_search(self):
        import io
        import numpy as np
        from PIL import Image

        img_path = os.path.join(self.temp_dir, "query frame.png")
        img = Image.new("RGB", (64, 64), color=(220, 40, 40))
        img.save(img_path)

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        encoded_png = buf.getvalue()

        with purpledb.open(self.temp_dir, dim=32) as db:
            db.add_synthetic_video("vid_a", count=10, fps=1.0)
            db.add_synthetic_video("vid_b", count=10, fps=1.0)

            hits = db.search("red", top_k=5, filter={"video_id": "vid_a", "start_sec": 0.0, "end_sec": 5.0})
            self.assertGreater(len(hits), 0)
            self.assertTrue(all(h.video_id == "vid_a" for h in hits))

            for query_img in (img_path, img, np.asarray(img), encoded_png):
                img_hits = db.search_by_image(query_img, top_k=3)
                self.assertGreater(len(img_hits), 0)
                self.assertLessEqual(len(img_hits), 3)

            with self.assertRaises(ValueError):
                db.add_decoded_frames("bad_ts", [(bytes(16 * 16 * 3), -1.0)], 16, 16)
            with self.assertRaises(ValueError):
                db.add_decoded_frames("bad_ts", [(bytes(16 * 16 * 3), float("nan"))], 16, 16)

    def test_real_ffmpeg_ingestion_special_filename_and_concurrent_stress(self):
        import concurrent.futures
        import shutil as _shutil
        import subprocess

        ffmpeg_exe = os.environ.get("PURPLEDB_FFMPEG_PATH") or _shutil.which("ffmpeg")
        if not ffmpeg_exe:
            try:
                import imageio_ffmpeg
                ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
            except Exception:
                ffmpeg_exe = None

        with purpledb.open(self.temp_dir, dim=32, fps=2.0) as db:
            if ffmpeg_exe and os.path.exists(ffmpeg_exe):
                old_ffmpeg = os.environ.get("PURPLEDB_FFMPEG_PATH")
                os.environ["PURPLEDB_FFMPEG_PATH"] = ffmpeg_exe
                try:
                    vid_path = os.path.join(self.temp_dir, "sample 'clip' (red) test.mp4")
                    subprocess.run(
                        [
                            ffmpeg_exe, "-nostdin", "-loglevel", "error", "-y",
                            "-f", "lavfi", "-i", "color=c=red:s=64x64:r=2", "-t", "1.5",
                            vid_path,
                        ],
                        check=True,
                    )
                    vid_id = db.add_video(vid_path)
                    self.assertTrue(len(vid_id) == 64)
                    # Idempotent re-ingest must preserve count
                    self.assertEqual(db.add_video(vid_path), vid_id)
                finally:
                    if old_ffmpeg is None:
                        os.environ.pop("PURPLEDB_FFMPEG_PATH", None)
                    else:
                        os.environ["PURPLEDB_FFMPEG_PATH"] = old_ffmpeg

            for i in range(6):
                db.add_synthetic_video(f"stress_v_{i}", count=4)

            def reader_task(idx):
                hits = db.search(f"red scene {idx}", top_k=3)
                return len(hits)

            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                counts = list(pool.map(reader_task, range(40)))
            self.assertTrue(all(c > 0 for c in counts))


if __name__ == "__main__":
    unittest.main()
