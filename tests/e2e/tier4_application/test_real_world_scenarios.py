"""Tier 4: End-to-End Real-World Application Workflows (5 Scenarios)."""

from __future__ import annotations

import concurrent.futures
import threading
import time
from pathlib import Path

import pytest
import purpledb


@pytest.mark.tier4
class TestRealWorldApplicationWorkflows:
    """Tier 4: Realistic Multi-Feature Application Scenarios."""

    @pytest.mark.slow
    @pytest.mark.xfail(reason="Milestone M2 pending: Full video pipeline with real ONNX CLIP", strict=False)
    def test_tier4_01_end_to_end_video_ingestion_and_retrieval(
        self, clean_db_dir: Path, repo_root: Path
    ) -> None:
        """Scenario 1: Complete Video Search Pipeline (F7, F9, F12, F19).
        
        Ingests real/synthetic video clip, extracts moments with timestamps,
        indexes vectors into HNSW graph, executes natural language search,
        and retrieves matching moments with positive similarity scores.
        """
        with purpledb.open(clean_db_dir) as db:
            # Check for sample video in test assets, otherwise use synthetic ingestion
            sample_mp4 = repo_root / "tests" / "test_data" / "sample.mp4"
            if sample_mp4.exists():
                vid_id = db.add_video(sample_mp4)
            else:
                db.add_synthetic_video("nature_clip_01", count=10)
                vid_id = "nature_clip_01"

            hits = db.search("river flowing through rocky forest", top_k=3)
            assert len(hits) > 0, "Query should return matching moments"
            top_hit = hits[0]
            assert top_hit.score > 0.0, f"Expected positive score, got {top_hit.score}"
            assert top_hit.end_sec >= top_hit.start_sec, "Timestamps must be non-decreasing"

    def test_tier4_02_video_library_lifecycle_and_churn(self, clean_db_dir: Path) -> None:
        """Scenario 2: Desktop Media Library Lifecycle (F11, F13, F19).
        
        Ingests 10 videos, queries collection, deletes 50% of the collection,
        ingests 2 new videos, and queries across the entire collection.
        Asserts deleted moments never appear and new videos are immediately discoverable.
        """
        with purpledb.open(clean_db_dir) as db:
            # 1. Ingest initial 10 videos
            for i in range(10):
                db.add_synthetic_video(f"collection_vid_{i}", count=5)
            assert db.stats().num_videos == 10

            # 2. Query initial library
            initial_hits = db.search("family vacation beach", top_k=5)
            assert len(initial_hits) == 5

            # 3. Delete 50% (videos 0 to 4)
            for i in range(5):
                db.delete_video(f"collection_vid_{i}")
            assert db.stats().num_videos == 5

            # 4. Ingest 2 new videos
            db.add_synthetic_video("new_clip_A", count=3)
            db.add_synthetic_video("new_clip_B", count=3)
            assert db.stats().num_videos == 7

            # 5. Verify deleted videos never appear
            hits = db.search("vacation", top_k=20)
            deleted_ids = {f"collection_vid_{i}" for i in range(5)}
            returned_ids = {h.video_id for h in hits}
            assert returned_ids.isdisjoint(deleted_ids), f"Deleted videos surfaced in search: {returned_ids & deleted_ids}"

            # 6. Verify new videos are discoverable
            new_hits = db.search("new clip", video_id="new_clip_A", top_k=2)
            assert len(new_hits) > 0

    def test_tier4_03_multimodal_hybrid_search(
        self, clean_db_dir: Path, mock_image_rgb: tuple[bytes, int, int, int]
    ) -> None:
        """Scenario 3: Multimodal Hybrid Search (F7, F9, F12).
        
        Uses visual keyframe example to identify target scene, then executes
        temporally constrained natural language query to pinpoint specific moment.
        """
        rgb_data, w, h, c = mock_image_rgb
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("action_movie", count=20)

            # Step 1: Visual search by image finds matching scene
            img_hits = db.search_by_image(rgb_data, width=w, height=h, channels=c, top_k=1)
            assert len(img_hits) > 0
            scene_hit = img_hits[0]

            # Step 2: Extract temporal bounds around discovered scene
            t_start = max(0.0, scene_hit.start_sec - 5.0)
            t_end = scene_hit.end_sec + 5.0

            # Step 3: Text query bounded to that temporal window
            refined_hits = db.search(
                "explosion car chase stunt",
                video_id=scene_hit.video_id,
                start_sec=t_start,
                end_sec=t_end,
                top_k=3,
            )
            assert isinstance(refined_hits, list)
            assert len(refined_hits) > 0, "Temporally constrained query must return at least one matching moment"
            for hit in refined_hits:
                assert hit.video_id == scene_hit.video_id
                assert hit.end_sec >= t_start and hit.start_sec <= t_end

    def test_tier4_04_high_concurrency_embedded_media_server(self, clean_db_dir: Path) -> None:
        """Scenario 4: High-Concurrency Embedded Server (F4, F11, F12).
        
        1 background writer continuously ingesting video clips while 4 reader threads
        execute simultaneous queries with filters. Asserts zero deadlocks, zero exceptions,
        and 100% query success rate.
        """
        stop_event = threading.Event()

        with purpledb.open(clean_db_dir) as db:
            # Seed with initial data
            db.add_synthetic_video("seed_vid", count=5)

            def _writer_task():
                idx = 0
                while not stop_event.is_set():
                    try:
                        db.add_synthetic_video(f"stream_vid_{idx}", count=2)
                        idx += 1
                        time.sleep(0.02)
                    except Exception as e:
                        return e
                return idx

            def _reader_task(thread_id: int):
                queries_done = 0
                for i in range(20):
                    hits = db.search(f"concurrent query {thread_id} item {i}", top_k=3)
                    assert isinstance(hits, list)
                    queries_done += 1
                    time.sleep(0.01)
                return queries_done

            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                writer_future = executor.submit(_writer_task)
                reader_futures = [executor.submit(_reader_task, i) for i in range(4)]

                try:
                    # Wait for readers to finish with bounded timeout
                    reader_counts = [f.result(timeout=10.0) for f in reader_futures]
                    assert all(c == 20 for c in reader_counts), "All reader queries must complete successfully"
                finally:
                    # Guaranteed writer termination even if reader queries fail or raise exceptions
                    stop_event.set()

                writer_res = writer_future.result(timeout=10.0)
                assert isinstance(writer_res, int) and writer_res > 0, "Writer should successfully ingest videos"

    def test_tier4_05_power_loss_and_cold_restart(
        self, clean_db_dir: Path, spawn_crashing_writer
    ) -> None:
        """Scenario 5: Power-Loss & Cold Restart Ingestion (F11, F14, F15).
        
        Continuous high-throughput indexing process killed mid-transaction.
        Engine restarts on cold boot, recovers WAL, verifies integrity, and
        resumes indexing without data corruption.
        """
        proc = spawn_crashing_writer(clean_db_dir)
        time.sleep(0.5)
        # Abrupt power loss simulation
        proc.kill()
        proc.wait(timeout=3.0)

        # Cold restart
        with purpledb.open(clean_db_dir) as db:
            initial_stats = db.stats()
            assert initial_stats.num_videos >= 1, "Database must retain committed batches across power cut"

            # Resume ingestion
            db.add_synthetic_video("resumed_vid", count=5)
            db.sync()

            updated_stats = db.stats()
            assert updated_stats.num_videos == initial_stats.num_videos + 1

            # Query recovered and newly indexed moments
            hits = db.search("post-recovery discovery", top_k=5)
            assert len(hits) > 0
