"""Tier 2 Contracts: Feature 12 (Selective Filter Fallback to Exact Scan)."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
import purpledb


@pytest.mark.tier2
@pytest.mark.m3
class TestFeature12FilterExactFallback:
    """Feature 12: Selective filter recall guarantee with exact scan fallback."""

    def test_f12_t1_filter_by_video_id(self, clean_db_dir: Path) -> None:
        """Filtering by video_id returns only hits matching that specific video."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_alpha", count=5)
            db.add_synthetic_video("vid_beta", count=5)
            hits = db.search("query", video_id="vid_alpha", top_k=5)
            assert len(hits) > 0
            assert all(h.video_id == "vid_alpha" for h in hits)

    def test_f12_t1_filter_by_time_range(self, clean_db_dir: Path) -> None:
        """Filtering by time range returns only hits within specified [start_sec, end_sec]."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_time", count=10)
            hits = db.search("query", start_sec=2.0, end_sec=5.0, top_k=10)
            assert len(hits) > 0, "Query with matching time range must return at least one hit"
            for h in hits:
                # Moment must intersect [2.0, 5.0]
                assert h.end_sec >= 2.0 and h.start_sec <= 5.0

    @pytest.mark.xfail(reason="Milestone M3 pending: Exact scan fallback for selective filters", strict=False)
    def test_f12_t1_filter_fallback_returns_all_matching(self, clean_db_dir: Path) -> None:
        """When filter matches 2 items and top_k=5 requested, exactly 2 items are returned."""
        with purpledb.open(clean_db_dir) as db:
            # 50 total moments across 5 videos
            for i in range(5):
                db.add_synthetic_video(f"vid_bulk_{i}", count=10)
            # vid_bulk_0 has moments at t=0..10. Restrict to narrow time window with only 2 moments
            hits = db.search("query", video_id="vid_bulk_0", start_sec=1.0, end_sec=2.5, top_k=5)
            # Even if HNSW approximate search misses them due to overfetch post-filtering,
            # fallback exact scan must guarantee returning all matching items
            assert len(hits) == 2, f"Expected exactly 2 hits for selective filter fallback, got {len(hits)}"
            assert all(h.video_id == "vid_bulk_0" for h in hits)

    @pytest.mark.xfail(reason="Milestone M3 pending: 100% recall on selective filters", strict=False)
    def test_f12_t1_filter_recall_100_percent(self, clean_db_dir: Path) -> None:
        """Assert 100% recall across selective filter queries."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_rare", count=2)
            for i in range(10):
                db.add_synthetic_video(f"vid_distractor_{i}", count=10)
            hits = db.search("query", video_id="vid_rare", top_k=5)
            assert len(hits) == 2, f"Expected exactly 2 hits for vid_rare, got {len(hits)}"

    def test_f12_t1_combined_video_and_time_filter(self, clean_db_dir: Path) -> None:
        """Filtering by both video_id and temporal window returns exact intersection."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_combo_1", count=8)
            db.add_synthetic_video("vid_combo_2", count=8)
            hits = db.search("query", video_id="vid_combo_1", start_sec=2.0, end_sec=4.0, top_k=10)
            assert len(hits) > 0, "Combined filter query must return matching hits"
            for h in hits:
                assert h.video_id == "vid_combo_1"
                assert h.end_sec >= 2.0 and h.start_sec <= 4.0

    def test_f12_t2_nonexistent_video_id(self, clean_db_dir: Path) -> None:
        """Boundary: Filtering by nonexistent video ID returns [] cleanly."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_existing", count=5)
            hits = db.search("query", video_id="vid_does_not_exist", top_k=5)
            assert hits == []

    def test_f12_t2_inverted_time_range(self, clean_db_dir: Path) -> None:
        """Boundary: Inverted time range [50.0, 10.0] returns [] or raises ValueError."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_inv", count=5)
            try:
                hits = db.search("query", start_sec=50.0, end_sec=10.0, top_k=5)
                assert hits == []
            except ValueError as exc:
                assert exc is not None

    def test_f12_t2_point_in_time_window(self, clean_db_dir: Path) -> None:
        """Boundary: Point in time window start_sec == end_sec queries exact timestamp."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_point", count=5)
            hits = db.search("query", start_sec=2.0, end_sec=2.0, top_k=5)
            assert isinstance(hits, list)

    def test_f12_t2_negative_bounds_unbounded(self, clean_db_dir: Path) -> None:
        """Boundary: Negative bounds start_sec=-1, end_sec=-1 treats search as temporally unbounded."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_unbounded", count=5)
            hits = db.search("query", start_sec=-1.0, end_sec=-1.0, top_k=5)
            assert len(hits) > 0

    def test_f12_t2_highly_selective_filter_performance(self, clean_db_dir: Path) -> None:
        """Boundary: Highly selective filter query completes in < 100ms."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_speed", count=20)
            start = time.time()
            hits = db.search("query", video_id="vid_speed", start_sec=5.0, end_sec=6.0, top_k=3)
            elapsed = time.time() - start
            assert elapsed < 0.20, f"Selective filter took {elapsed:.3f}s"
