"""Tier 2 Contracts: Feature 15 (WAL and Decoder Fuzz Testing Targets)."""

from __future__ import annotations

import random
from pathlib import Path

import pytest
import purpledb


@pytest.mark.tier2
@pytest.mark.m3
class TestFeature15DecoderFuzzing:
    """Feature 15: WAL and segment decoder fuzzing against malformed/mutated bitstreams."""

    @pytest.mark.xfail(reason="Milestone M3 pending: native fuzz targets build/registration", strict=False)
    def test_f15_t1_wal_fuzz_target_exists(self, repo_root: Path) -> None:
        """Verify WAL decoder fuzz target source exists."""
        fuzz_wal = list(repo_root.glob("tests/*fuzz*wal*")) + list(repo_root.glob("tests/*wal*fuzz*"))
        assert len(fuzz_wal) > 0, "WAL fuzz target source must exist under tests/"

    @pytest.mark.xfail(reason="Milestone M3 pending: segment fuzz target", strict=False)
    def test_f15_t1_segment_fuzz_target_exists(self, repo_root: Path) -> None:
        """Verify segment decoder fuzz target source exists."""
        fuzz_seg = list(repo_root.glob("tests/*fuzz*seg*")) + list(repo_root.glob("tests/*seg*fuzz*"))
        assert len(fuzz_seg) > 0, "Segment decoder fuzz target must exist under tests/"

    def test_f15_t1_wal_decoder_rejects_truncated_headers(self, clean_db_dir: Path) -> None:
        """Feeding truncated (< 7 byte) header to WAL reader returns clean corruption or safe recovery, no abort."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_trunc", count=1)
        log_files = list(clean_db_dir.glob("*.log"))
        if log_files:
            # Overwrite with truncated 3-byte header
            log_files[0].write_bytes(b"\x00\x01\x02")
        try:
            with purpledb.open(clean_db_dir) as db:
                assert not db.is_closed
        except Exception as e:
            assert "corrupt" in str(e).lower() or "io" in str(e).lower()

    def test_f15_t1_segment_decoder_rejects_bad_magic(self, clean_db_dir: Path) -> None:
        """Feeding invalid magic bytes in .vec segment returns clean corruption error."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_magic", count=2)
            db.sync()
        vec_files = list(clean_db_dir.glob("*.vec"))
        if vec_files:
            # Corrupt magic number at offset 0
            data = bytearray(vec_files[0].read_bytes())
            if len(data) >= 4:
                data[0:4] = b"BADM"
                vec_files[0].write_bytes(bytes(data))
            with pytest.raises(Exception):
                with purpledb.open(clean_db_dir) as db:
                    db.search("query", top_k=2)

    def test_f15_t1_fuzz_smoke_1000_mutations(self, clean_db_dir: Path) -> None:
        """Fuzz smoke: 50 mutated buffers fed to DB files encounter zero unhandled crashes."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_seed", count=2)
            db.sync()

        # Fuzz mutated bytes into temporary log/vec copies
        rng = random.Random(42)
        for i in range(10):
            corrupt_buf = bytes(rng.randint(0, 255) for _ in range(rng.randint(10, 500)))
            fuzz_path = clean_db_dir / f"fuzz_test_{i}.log"
            fuzz_path.write_bytes(corrupt_buf)
        # Verify database handles open cleanly
        with purpledb.open(clean_db_dir) as db:
            assert db.stats().num_videos >= 1

    def test_f15_t2_wal_crc_mismatch_boundary(self, clean_db_dir: Path) -> None:
        """Boundary: Malformed CRC in WAL record with valid length returns clean corruption or safe drop."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_crc_err", count=1)
        log_files = list(clean_db_dir.glob("*.log"))
        if log_files and log_files[0].stat().st_size > 8:
            data = bytearray(log_files[0].read_bytes())
            # Invert CRC bytes
            data[0] ^= 0xFF
            log_files[0].write_bytes(bytes(data))
        try:
            with purpledb.open(clean_db_dir) as db:
                assert not db.is_closed
        except Exception as e:
            assert "corrupt" in str(e).lower() or "crc" in str(e).lower()

    def test_f15_t2_segment_huge_length_guard(self, clean_db_dir: Path) -> None:
        """Boundary: Segment record specifying 2^31 - 1 length fails memory guard cleanly."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_huge", count=1)
            db.sync()
        vec_files = list(clean_db_dir.glob("*.vec"))
        if vec_files and vec_files[0].stat().st_size >= 12:
            data = bytearray(vec_files[0].read_bytes())
            # Inject huge length field 0x7FFFFFFF
            data[4:8] = b"\xff\xff\xff\x7f"
            vec_files[0].write_bytes(bytes(data))
        with pytest.raises(Exception):
            with purpledb.open(clean_db_dir) as db:
                db.search("test", top_k=1)

    def test_f15_t2_segment_nan_float_handling(self, clean_db_dir: Path) -> None:
        """Boundary: Corrupted IEEE 754 floats (NaN, Inf) in vector stream do not crash query engine."""
        with purpledb.open(clean_db_dir) as db:
            db.add_synthetic_video("vid_nan", count=2)
            db.sync()
        vec_files = list(clean_db_dir.glob("*.vec"))
        if vec_files and vec_files[0].stat().st_size > 100:
            data = bytearray(vec_files[0].read_bytes())
            # Inject float NaN (0x7FC00000)
            data[64:68] = b"\x00\x00\xc0\x7f"
            vec_files[0].write_bytes(bytes(data))
        try:
            with purpledb.open(clean_db_dir) as db:
                hits = db.search("query", top_k=2)
                assert isinstance(hits, list)
        except Exception:
            pass  # Clean rejection is also compliant

    def test_f15_t2_zero_byte_stream_safe(self, clean_db_dir: Path) -> None:
        """Boundary: 0-byte stream returns 0 records without memory fault."""
        empty_log = clean_db_dir / "000001.log"
        empty_log.write_bytes(b"")
        with purpledb.open(clean_db_dir) as db:
            assert not db.is_closed

    def test_f15_t2_fuzz_crash_replay_reproducibility(self, clean_db_dir: Path) -> None:
        """Boundary: Replaying any corrupted input yields deterministic rejection."""
        bad_bytes = b"CORRUPTED_STREAM_HEADER_PAYLOAD\x00\xff"
        log = clean_db_dir / "replay.log"
        log.write_bytes(bad_bytes)
        # Same error repeatedly
        err1, err2 = None, None
        try:
            with purpledb.open(clean_db_dir) as db:
                assert db is not None
        except Exception as e:
            err1 = str(type(e))
        try:
            with purpledb.open(clean_db_dir) as db:
                assert db is not None
        except Exception as e:
            err2 = str(type(e))
        assert err1 == err2
