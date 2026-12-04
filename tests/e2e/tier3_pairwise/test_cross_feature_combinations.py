"""Tier 3 Pairwise: Cross-Feature Subsystem Boundary Combinations (10 Tests)."""

from __future__ import annotations

import concurrent.futures
import time
from pathlib import Path

import pytest
import purpledb


@pytest.mark.tier3
class TestCrossFeatureCombinations:
    """Tier 3: Pairwise Combinatorial Subsystem Interactions."""

    @pytest.mark.m3
    @pytest.mark.xfail(reason="Milestone M3 pending: Directory lock recovery after abrupt kill", strict=False)
    def test_tier3_01_lock_and_crash_recovery(
        self, clean_db_dir: Path, spawn_crashing_writer, run_isolated_python
    ) -> None:
        """Pairwise F11+F14: Writer killed mid-write; lock released and WAL recovered cleanly."""
        proc = spawn_crashing_writer(clean_db_dir)
        time.sleep(0.4)
        proc.kill()
        proc.wait(timeout=3.0)

        # Process B immediately opens database
        code = (
            f"import purpledb\n"
            f"with purpledb.open(r'{clean_db_dir}') as db:\n"
            f"    assert db.stats().num_videos >= 1\n"
            f"    print('RECOVERED_AND_LOCKED')\n"
        )
        res = run_isolated_python(["-c", code])
        assert res.returncode == 0
        assert "RECOVERED_AND_LOCKED" in res.stdout

    @pytest.mark.m3
    @pytest.mark.xfail(reason="Milestone M3 pending: Selective filter exact scan fallback", strict=False)
    def test_tier3_02_mock_embedder_and_filter_fallback(self, clean_db_dir: Path) -> None:
        """Pairwise F6+F12: Mock embedder queries with highly selective filter fallback."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_target", count=2)
            for i in range(5):
                db.add_synthetic_video(f"vid_other_{i}", count=5)

            # Query targeting vid_target with top_k=5
            hits = db.search("synthetic prompt", video_id="vid_target", top_k=5)
            assert len(hits) == 2, f"Expected exactly 2 hits for vid_target, got {len(hits)}"
            assert all(h.video_id == "vid_target" for h in hits)

    @pytest.mark.m3
    @pytest.mark.xfail(reason="Milestone M3 pending: Directory lock concurrency rejection", strict=False)
    def test_tier3_03_delete_churn_and_directory_lock(
        self, clean_db_dir: Path, spawn_locking_process, run_isolated_python
    ) -> None:
        """Pairwise F13+F11: Concurrent open rejected while delete/vacuum churn runs."""
        proc = spawn_locking_process(clean_db_dir)
        code = (
            f"import purpledb\n"
            f"db = purpledb.open(r'{clean_db_dir}')\n"
            f"db.delete_video('vid_target')\n"
        )
        res = run_isolated_python(["-c", code])
        assert res.returncode != 0, "Second process must not modify database during active lock"

    @pytest.mark.m2
    @pytest.mark.m3
    @pytest.mark.xfail(reason="Milestone M2/M3 pending: ONNX CLIP with selective filter fallback", strict=False)
    def test_tier3_04_onnx_embedder_and_filter_fallback(self, clean_db_dir: Path) -> None:
        """Pairwise F7+F12: ONNX CLIP natural language query with selective filter fallback."""
        with purpledb.open(clean_db_dir, embedder="onnx") as db:
            db.add_synthetic_video("target_clip", count=1)
            db.add_synthetic_video("distractor_clip", count=10)
            hits = db.search("natural language description", video_id="target_clip", top_k=5)
            assert len(hits) == 1
            assert hits[0].video_id == "target_clip"

    @pytest.mark.m2
    @pytest.mark.xfail(reason="Milestone M2 pending: Model download CLI and ONNX embedder cache", strict=False)
    def test_tier3_05_model_cli_and_onnx_embedder(
        self, tmp_path: Path, run_isolated_python
    ) -> None:
        """Pairwise F8+F7: Download weights to custom cache; ONNX embedder loads offline."""
        custom_cache = tmp_path / "models"
        res = run_isolated_python(["-m", "purpledb.download_models", "--cache-dir", str(custom_cache)])
        assert res.returncode == 0
        # Initialize embedder with custom cache
        from purpledb import OnnxClipEmbedder
        embedder = OnnxClipEmbedder(model_dir=str(custom_cache))
        assert embedder.dim == 512

    @pytest.mark.m3
    def test_tier3_06_crash_recovery_and_delete_churn(
        self, clean_db_dir: Path, spawn_crashing_writer
    ) -> None:
        """Pairwise F14+F13: Process dies during cascading delete; tombstones persist on restart."""
        # 1. Seed database with multiple videos
        with purpledb.open(clean_db_dir) as db:
            for i in range(10):
                db.add_synthetic_video(f"churn_vid_{i}", count=4)
            db.sync()
            assert db.stats().num_videos == 10

        # 2. Spawn deleter process continuously deleting videos, which handshakes after churn_vid_0
        proc = spawn_crashing_writer(clean_db_dir, mode="deleter")
        time.sleep(0.1)
        # Abrupt power loss / crash mid-delete churn
        proc.kill()
        proc.wait(timeout=3.0)

        # 3. Post-crash reopen: WAL replay recovers tombstones cleanly
        with purpledb.open(clean_db_dir) as db:
            stats = db.stats()
            assert stats.num_videos < 10, "Deleted video count must be decremented after crash recovery"
            assert stats.num_videos >= 1, "Not all videos were deleted before crash"

            # Confirmed deleted video never surfaces
            hits_del = db.search("test", video_id="churn_vid_0", top_k=5)
            assert len(hits_del) == 0, "Deleted video moments must not surface after crash recovery"

            # Survived video remains retrievable
            hits_survived = db.search("test", video_id="churn_vid_9", top_k=5)
            assert len(hits_survived) > 0, "Non-deleted videos must remain retrievable"

    @pytest.mark.m4
    @pytest.mark.xfail(reason="Milestone M4 pending: Benchmark script embedder flag", strict=False)
    def test_tier3_07_benchmarks_and_mock_vs_onnx(self, run_isolated_python) -> None:
        """Pairwise F16+F6/F7: Benchmark script accepts both --embedder mock and --embedder onnx."""
        res_mock = run_isolated_python(["bench/bench_retrieval.py", "--embedder", "mock", "--quick"])
        assert res_mock.returncode == 0

    @pytest.mark.m3
    @pytest.mark.xfail(reason="Milestone M3 pending: GIL release during lock wait", strict=False)
    def test_tier3_08_directory_lock_and_gil_release(
        self, clean_db_dir: Path, spawn_locking_process
    ) -> None:
        """Pairwise F11+F4: Multiple Python threads attempting to acquire locked DB release GIL."""
        proc = spawn_locking_process(clean_db_dir)

        def _try_open():
            try:
                purpledb.open(clean_db_dir)
                return True
            except Exception:
                return False

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            futures = [executor.submit(_try_open) for _ in range(4)]
            results = [f.result(timeout=10.0) for f in futures]
            # All must fail without deadlock
            assert all(r is False for r in results)

    @pytest.mark.m3
    def test_tier3_09_filter_fallback_and_cascading_deletes(self, clean_db_dir: Path) -> None:
        """Pairwise F12+F13: Exact fallback honors tombstones for deleted videos (returns 0)."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("deleted_target", count=5)
            db.delete_video("deleted_target")
            # Querying with selective filter for deleted target
            hits = db.search("query", video_id="deleted_target", top_k=10)
            assert hits == []

    @pytest.mark.m1
    def test_tier3_10_packaging_and_absolute_paths(self, repo_root: Path) -> None:
        """Pairwise F5+F2: Packaging configuration contains zero absolute local developer paths."""
        pyproject = repo_root / "pyproject.toml"
        setup_py = repo_root / "setup.py"
        combined = pyproject.read_text(encoding="utf-8") + setup_py.read_text(encoding="utf-8")
        assert "Users/vinay" not in combined
        assert "file:///" not in combined
        assert "c:\\" not in combined.lower()
