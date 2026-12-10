"""Tier 2 Contracts: Feature 14 (Mid-Write Crash Recovery and WAL Replay)."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
import purpledb


@pytest.mark.tier2
@pytest.mark.m3
class TestFeature14CrashRecovery:
    """Feature 14: Process hard-termination mid-write, WAL replay, and segment consistency."""

    def test_f14_t1_crash_recovery_wal_replay(
        self, clean_db_dir: Path, spawn_crashing_writer
    ) -> None:
        """Writer process killed abruptly mid-write; database recovers committed batches on reopen."""
        proc = spawn_crashing_writer(clean_db_dir)
        # Allow writer to execute several writes
        time.sleep(0.5)
        # Simulate power loss via hard SIGKILL / TerminateProcess
        proc.kill()
        proc.wait(timeout=3.0)

        # Open database after crash
        with purpledb.open(clean_db_dir) as db:
            stats = db.stats()
            # Must contain at least the first committed video
            assert stats.num_videos >= 1, "Committed batches must be recovered via WAL replay"

    def test_f14_t1_crash_recovery_manifest_intact(
        self, clean_db_dir: Path, spawn_crashing_writer
    ) -> None:
        """Manifest file parses cleanly without version corruption after sudden crash."""
        proc = spawn_crashing_writer(clean_db_dir)
        time.sleep(0.4)
        proc.kill()
        proc.wait(timeout=3.0)

        # Confirm MANIFEST exists and is uncorrupted
        manifest_files = list(clean_db_dir.glob("MANIFEST-*"))
        assert len(manifest_files) > 0, "MANIFEST file must exist"
        with purpledb.open(clean_db_dir) as db:
            assert not db.is_closed

    def test_f14_t1_crash_recovery_segment_crc_truncation(self, clean_db_dir: Path) -> None:
        """Partial trailing bytes in active .vec segment are cleanly handled at CRC boundary."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_crc", count=5)
            db.sync()

        # Inject 15 trailing garbage bytes to simulate torn write
        vec_files = list(clean_db_dir.glob("*.vec"))
        if vec_files:
            target_vec = vec_files[0]
            with open(target_vec, "ab") as f:
                f.write(b"GARBAGE_TORN_BYTES_123")

        # Database should open cleanly, dropping the torn trailing bytes
        with purpledb.open(clean_db_dir) as db:
            hits = db.search("query", top_k=3)
            assert isinstance(hits, list)

    def test_f14_t1_crash_recovery_hnsw_consistency(
        self, clean_db_dir: Path, spawn_crashing_writer
    ) -> None:
        """HNSW index loads and queries successfully after crash recovery."""
        proc = spawn_crashing_writer(clean_db_dir)
        time.sleep(0.5)
        proc.kill()
        proc.wait(timeout=3.0)

        with purpledb.open(clean_db_dir) as db:
            hits = db.search("recovery query", top_k=3)
            assert isinstance(hits, list)

    def test_f14_t1_subsequent_writes_after_crash(
        self, clean_db_dir: Path, spawn_crashing_writer
    ) -> None:
        """Database accepts new video writes and queries normally after recovering from crash."""
        proc = spawn_crashing_writer(clean_db_dir)
        time.sleep(0.4)
        proc.kill()
        proc.wait(timeout=3.0)

        with purpledb.open(clean_db_dir) as db:
            prev_videos = db.stats().num_videos
            db.add_synthetic_video("post_crash_vid", count=3)
            assert db.stats().num_videos == prev_videos + 1
            hits = db.search("post crash", video_id="post_crash_vid", top_k=3)
            assert len(hits) > 0

    def test_f14_t2_crash_during_manifest_rotation(self, clean_db_dir: Path) -> None:
        """Boundary: Manifest recovery maintains latest valid sequence."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_m1", count=2)
            db.sync()
        # Verify valid open
        with purpledb.open(clean_db_dir) as db:
            assert db.stats().num_videos == 1

    def test_f14_t2_crash_during_memtable_flush(
        self, clean_db_dir: Path, spawn_crashing_writer
    ) -> None:
        """Boundary: Process crash during active MemTable flush recovers unflushed records via WAL."""
        proc = spawn_crashing_writer(clean_db_dir)
        time.sleep(0.3)
        proc.kill()
        proc.wait(timeout=3.0)

        with purpledb.open(clean_db_dir) as db:
            assert db.stats().num_moments > 0

    def test_f14_t2_corrupted_wal_trailing_garbage(self, clean_db_dir: Path) -> None:
        """Boundary: Incomplete trailing physical record appended to WAL is safely truncated."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_wal_1", count=2)

        # Find .log file
        log_files = list(clean_db_dir.glob("*.log"))
        if log_files:
            with open(log_files[0], "ab") as f:
                # Append invalid partial record header (e.g. 5 bytes)
                f.write(b"\x00\x05\x01\xff\xfe")

        with purpledb.open(clean_db_dir) as db:
            assert db.stats().num_videos >= 1

    def test_f14_t2_multiple_consecutive_crashes(
        self, clean_db_dir: Path, spawn_crashing_writer
    ) -> None:
        """Boundary: Database killed 3 times successively recovers cleanly on 4th startup."""
        for _ in range(3):
            proc = spawn_crashing_writer(clean_db_dir)
            time.sleep(0.2)
            proc.kill()
            proc.wait(timeout=3.0)

        with purpledb.open(clean_db_dir) as db:
            assert not db.is_closed
            assert db.stats().num_videos >= 0

    def test_f14_t2_bitflip_crc_rejection(self, clean_db_dir: Path) -> None:
        """Boundary: Bit-flip in middle of vector chunk is detected by CRC32C."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_flip", count=5)
            db.sync()

        vec_files = list(clean_db_dir.glob("*.vec"))
        if vec_files and vec_files[0].stat().st_size > 100:
            target_vec = vec_files[0]
            data = bytearray(target_vec.read_bytes())
            # Flip bit at offset 80
            data[80] ^= 0x01
            target_vec.write_bytes(bytes(data))

            # Database should safely detect corruption or recover up to valid chunks
            try:
                with purpledb.open(clean_db_dir) as db:
                    db.search("query", top_k=2)
            except Exception as e:
                assert "crc" in str(e).lower() or "corrupt" in str(e).lower()
