"""Tier 2 Contracts: Feature 6 (MockEmbedder Refactoring & Offline Verification)."""

from __future__ import annotations

import concurrent.futures
import socket
from pathlib import Path

import pytest
import purpledb


@pytest.mark.tier2
@pytest.mark.m2
class TestFeature06MockEmbedder:
    """Feature 6: MockEmbedder unit operation, deterministic offline behavior, and interface contract."""

    @pytest.mark.xfail(reason="Milestone M2 pending: embedder='mock' explicit parameter", strict=False)
    def test_f06_t1_mock_embedder_named_mock(self, clean_db_dir: Path) -> None:
        """Verify opening with embedder='mock' succeeds."""
        db = purpledb.open(clean_db_dir, embedder="mock")
        try:
            assert not db.is_closed, "Database should be open"
        finally:
            db.close()
        assert db.is_closed, "Database should be closed"

    def test_f06_t1_mock_embedder_offline_synthetic_ingest(self, clean_db_dir: Path) -> None:
        """Ingest synthetic video using mock embedder with zero network calls."""
        with purpledb.open(clean_db_dir) as db:
            moments_added = db.add_synthetic_video("vid_mock_01", count=10)
            assert moments_added > 0, "Synthetic ingest should yield indexed moments"
            stats = db.stats()
            assert stats.num_videos >= 1, "Stats should record at least 1 video"
            assert stats.num_moments == moments_added, "Stats moments must match moments added"

    def test_f06_t1_mock_embedder_deterministic_vectors(self, clean_db_dir: Path) -> None:
        """Assert identical text queries return identical score rankings."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_det_01", count=5)
            hits_1 = db.search("fast red sports car", top_k=3)
            hits_2 = db.search("fast red sports car", top_k=3)
            assert len(hits_1) == len(hits_2), "Hits counts should match"
            for h1, h2 in zip(hits_1, hits_2):
                assert h1.video_id == h2.video_id, "Video IDs must match"
                assert pytest.approx(h1.score, rel=1e-5) == h2.score, "Scores must be identical"
                assert h1.start_sec == h2.start_sec, "Timestamps must match"

    def test_f06_t1_mock_embedder_configurable_dim(self, tmp_path: Path) -> None:
        """Verify mock embedder supports configurable dimensions (e.g. 512)."""
        dim_db = tmp_path / "dim_db"
        with purpledb.open(dim_db, dim=512) as db:
            db.add_synthetic_video("vid_512", count=2)
            hits = db.search("query", top_k=1)
            assert len(hits) >= 1

    @pytest.mark.xfail(reason="Milestone M2 pending: mock_embedder.h header rename", strict=False)
    def test_f06_t1_header_mock_embedder_exists(self, repo_root: Path) -> None:
        """Verify C++ header core/embed/mock_embedder.h exists."""
        hdr = repo_root / "core" / "embed" / "mock_embedder.h"
        assert hdr.exists(), "core/embed/mock_embedder.h must exist after M2 rename"

    def test_f06_t2_mock_embedder_empty_query(self, clean_db_dir: Path) -> None:
        """Boundary: Querying with empty string '' returns valid results without crash."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_empty_q", count=3)
            hits = db.search("", top_k=3)
            assert isinstance(hits, list), "Empty query should return a list"

    def test_f06_t2_mock_embedder_large_top_k(self, clean_db_dir: Path) -> None:
        """Boundary: Requesting top_k=10000 when DB has fewer moments returns available hits without crash."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_small", count=5)
            hits = db.search("test query", top_k=10000)
            assert len(hits) <= 5, "Cannot return more hits than indexed moments"

    def test_f06_t2_mock_embedder_offline_isolation(self, clean_db_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Boundary: Verify mock embedder functions completely offline when socket is blocked."""

        def _guarded_socket(*args, **kwargs):
            raise OSError("Network access forbidden in offline mock test")

        monkeypatch.setattr(socket, "socket", _guarded_socket)
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_offline", count=3)
            hits = db.search("offline test", top_k=2)
            assert isinstance(hits, list)

    def test_f06_t2_mock_embedder_thread_safety(self, clean_db_dir: Path) -> None:
        """Boundary: 8 concurrent threads querying mock embedder simultaneously."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_thread_safe", count=10)

            def _query_worker(worker_id: int):
                results = []
                for i in range(10):
                    hits = db.search(f"thread query {worker_id} iter {i}", top_k=3)
                    results.append(len(hits))
                return results

            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
                futures = [executor.submit(_query_worker, i) for i in range(8)]
                for f in concurrent.futures.as_completed(futures):
                    res = f.result()
                    assert len(res) == 10
                    assert all(count > 0 for count in res)

    @pytest.mark.xfail(reason="Milestone M2 pending: invalid embedder parameter validation", strict=False)
    def test_f06_t2_invalid_embedder_name_rejected(self, clean_db_dir: Path) -> None:
        """Boundary: Supplying invalid embedder name raises ValueError."""
        with pytest.raises(ValueError):
            purpledb.open(clean_db_dir, embedder="unsupported_model_123")
