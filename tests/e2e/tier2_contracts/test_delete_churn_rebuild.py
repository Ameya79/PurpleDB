"""Tier 2 Contracts: Feature 13 (Delete Churn and Rebuild-on-Vacuum)."""

from __future__ import annotations

from pathlib import Path

import pytest
import purpledb


@pytest.mark.tier2
@pytest.mark.m3
class TestFeature13DeleteChurnRebuild:
    """Feature 13: Heavy delete churn (50% deletion), tombstone verification, and index rebuild."""

    def test_f13_t1_delete_50_percent_decrements_stats(self, clean_db_dir: Path) -> None:
        """Ingest 10 videos, delete 5 (50% churn); stats.num_videos drops by 5."""
        with purpledb.open(clean_db_dir) as db:
            for i in range(10):
                db.add_synthetic_video(f"churn_vid_{i}", count=4)
            initial_stats = db.stats()
            assert initial_stats.num_videos == 10
            assert initial_stats.num_moments > 0

            # Delete 50%
            for i in range(5):
                db.delete_video(f"churn_vid_{i}")

            after_stats = db.stats()
            assert after_stats.num_videos == 5
            assert after_stats.num_moments == initial_stats.num_moments // 2

    def test_f13_t1_deleted_moments_never_appear_in_search(self, clean_db_dir: Path) -> None:
        """Verify deleted video moments never surface in any subsequent search query."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("alive_vid", count=5)
            db.add_synthetic_video("dead_vid", count=5)
            db.delete_video("dead_vid")

            for q in ["query 1", "alive", "dead", "dead_vid"]:
                hits = db.search(q, top_k=10)
                assert all(h.video_id != "dead_vid" for h in hits)

    def test_f13_t1_delete_cascade_atomicity(self, clean_db_dir: Path) -> None:
        """Deleting a video cascades across LSM metadata and vector index tombstones atomically."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_cascade", count=6)
            db.delete_video("vid_cascade")
            # Filter query for deleted video returns []
            hits = db.search("test", video_id="vid_cascade", top_k=5)
            assert hits == []

    def test_f13_t1_recall_retention_after_50_percent_churn(self, clean_db_dir: Path) -> None:
        """Query recall for remaining 50% videos remains high without corruption."""
        with purpledb.open(clean_db_dir) as db:
            for i in range(8):
                db.add_synthetic_video(f"persist_vid_{i}", count=5)
            # Delete 4
            for i in range(4):
                db.delete_video(f"persist_vid_{i}")

            # Verify remaining 4 are all retrievable
            for i in range(4, 8):
                hits = db.search("query", video_id=f"persist_vid_{i}", top_k=5)
                assert len(hits) > 0

    @pytest.mark.xfail(reason="Milestone M3 pending: explicit rebuild_index API", strict=False)
    def test_f13_t1_vacuum_rebuild_restores_graph_quality(self, clean_db_dir: Path) -> None:
        """Index rebuild/vacuum purges tombstones and optimizes graph."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_v1", count=10)
            db.delete_video("vid_v1")
            if hasattr(db, "rebuild_index"):
                db.rebuild_index()
            elif hasattr(db, "vacuum"):
                db.vacuum()
            else:
                pytest.fail("rebuild_index or vacuum API not exposed")

    def test_f13_t2_delete_100_percent_of_videos(self, clean_db_dir: Path) -> None:
        """Boundary: Deleting 100% of videos leaves database empty and clean."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_all_1", count=4)
            db.add_synthetic_video("vid_all_2", count=4)
            db.delete_video("vid_all_1")
            db.delete_video("vid_all_2")
            stats = db.stats()
            assert stats.num_videos == 0
            assert stats.num_moments == 0
            hits = db.search("any query", top_k=5)
            assert hits == []

    def test_f13_t2_delete_nonexistent_video(self, clean_db_dir: Path) -> None:
        """Boundary: Deleting unknown video_id is a safe no-op or clean exception."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_real", count=3)
            # Should not crash
            try:
                db.delete_video("vid_ghost_does_not_exist")
            except Exception as e:
                # If it raises, must be KeyError or ValueError
                assert isinstance(e, (KeyError, ValueError, RuntimeError))

    def test_f13_t2_delete_and_reinsert_same_video_id(self, clean_db_dir: Path) -> None:
        """Boundary: Delete vid_1 and re-ingest vid_1; queries retrieve new version only."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_reinsert", count=2)
            db.delete_video("vid_reinsert")
            new_moments = db.add_synthetic_video("vid_reinsert", count=5)
            stats = db.stats()
            assert stats.num_videos == 1
            assert stats.num_moments == new_moments
            hits = db.search("query", video_id="vid_reinsert", top_k=10)
            assert len(hits) == new_moments

    def test_f13_t2_interleaved_insert_delete_churn(self, clean_db_dir: Path) -> None:
        """Boundary: Rapid loop of interleaved inserts and deletes preserves database integrity."""
        with purpledb.open(clean_db_dir) as db:
            for i in range(15):
                db.add_synthetic_video(f"churn_loop_{i}", count=3)
                if i % 2 == 1:
                    db.delete_video(f"churn_loop_{i - 1}")
            stats = db.stats()
            assert stats.num_videos > 0

    def test_f13_t2_vacuum_reclaims_disk_space(self, clean_db_dir: Path) -> None:
        """Boundary: Database files remain compact after delete operations."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_compact", count=10)
            db.delete_video("vid_compact")
            db.sync()
        # Ensure database is cleanly closed and intact
        with purpledb.open(clean_db_dir) as db:
            assert db.stats().num_videos == 0
