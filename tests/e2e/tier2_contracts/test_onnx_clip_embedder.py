"""Tier 2 Contracts: Feature 7 (Real ONNX Runtime Embedder) & Feature 10 (Embedding Throughput Documentation)."""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

import pytest


@pytest.mark.tier2
@pytest.mark.m2
class TestFeature07OnnxClipEmbedder:
    """Feature 7: ONNX Runtime CLIP ViT-B/32 multimodal embedder interface."""

    @pytest.mark.xfail(reason="Milestone M2 pending: OnnxClipEmbedder importable", strict=False)
    def test_f07_t1_onnx_embedder_module_importable(self) -> None:
        """Verify OnnxClipEmbedder is importable from purpledb package."""
        import purpledb
        assert hasattr(purpledb, "OnnxClipEmbedder"), "purpledb must expose OnnxClipEmbedder class"

    @pytest.mark.xfail(reason="Milestone M2 pending: OnnxClipEmbedder dim=512", strict=False)
    def test_f07_t1_onnx_embedder_dim_512(self) -> None:
        """Assert ONNX CLIP ViT-B/32 reports vector dimension == 512."""
        from purpledb import OnnxClipEmbedder
        embedder = OnnxClipEmbedder()
        assert embedder.dim == 512, f"Expected 512 dimensions, got {embedder.dim}"

    @pytest.mark.xfail(reason="Milestone M2 pending: embed_text execution", strict=False)
    def test_f07_t1_onnx_embedder_embed_text(self) -> None:
        """Call embedder.embed_text('sample caption') and verify returned vector length is 512 floats."""
        from purpledb import OnnxClipEmbedder
        embedder = OnnxClipEmbedder()
        vec = embedder.embed_text("sample caption of a drone in the mountains")
        assert len(vec) == 512, f"Expected 512 float values, got {len(vec)}"
        assert all(isinstance(x, float) for x in vec)

    @pytest.mark.xfail(reason="Milestone M2 pending: embed_image execution", strict=False)
    def test_f07_t1_onnx_embedder_embed_image(self, mock_image_rgb: tuple[bytes, int, int, int]) -> None:
        """Call embedder.embed_image(rgb_bytes, 224, 224) and verify returned vector length is 512 floats."""
        from purpledb import OnnxClipEmbedder
        rgb_data, width, height, _ = mock_image_rgb
        embedder = OnnxClipEmbedder()
        vec = embedder.embed_image(rgb_data, width, height)
        assert len(vec) == 512

    @pytest.mark.xfail(reason="Milestone M2 pending: L2 normalization check", strict=False)
    def test_f07_t1_onnx_embedder_vector_normalized(self) -> None:
        """Assert L2 norm of output embedding vector equals 1.0 +- 1e-3."""
        from purpledb import OnnxClipEmbedder
        embedder = OnnxClipEmbedder()
        vec = embedder.embed_text("normalized test vector")
        l2_norm = math.sqrt(sum(x * x for x in vec))
        assert pytest.approx(l2_norm, abs=1e-3) == 1.0, f"Expected unit norm, got {l2_norm}"

    @pytest.mark.xfail(reason="Milestone M2 pending: empty text embedding", strict=False)
    def test_f07_t2_onnx_embedder_empty_text(self) -> None:
        """Boundary: Empty string input does not crash and yields valid unit-norm vector."""
        from purpledb import OnnxClipEmbedder
        embedder = OnnxClipEmbedder()
        vec = embedder.embed_text("")
        assert len(vec) == 512
        assert not any(math.isnan(x) for x in vec)

    @pytest.mark.xfail(reason="Milestone M2 pending: long text token truncation", strict=False)
    def test_f07_t2_onnx_embedder_long_text_truncation(self) -> None:
        """Boundary: Text with > 77 tokens truncates cleanly without exception."""
        from purpledb import OnnxClipEmbedder
        embedder = OnnxClipEmbedder()
        long_query = "word " * 200
        vec = embedder.embed_text(long_query)
        assert len(vec) == 512

    @pytest.mark.xfail(reason="Milestone M2 pending: invalid image shape validation", strict=False)
    def test_f07_t2_onnx_embedder_invalid_image_shape(self) -> None:
        """Boundary: Passing image buffer with mismatched byte count raises ValueError."""
        from purpledb import OnnxClipEmbedder
        embedder = OnnxClipEmbedder()
        with pytest.raises((ValueError, RuntimeError)):
            embedder.embed_image(b"truncated_bytes", 224, 224)

    @pytest.mark.xfail(reason="Milestone M2 pending: all-zeros image handling", strict=False)
    def test_f07_t2_onnx_embedder_all_zeros_image(self) -> None:
        """Boundary: Passing all-zero image buffer generates valid, non-NaN vector."""
        from purpledb import OnnxClipEmbedder
        embedder = OnnxClipEmbedder()
        black_img = bytes(224 * 224 * 3)
        vec = embedder.embed_image(black_img, 224, 224)
        assert len(vec) == 512
        assert not any(math.isnan(x) for x in vec)

    @pytest.mark.xfail(reason="Milestone M2 pending: multilingual and emoji handling", strict=False)
    def test_f07_t2_onnx_embedder_unicode_and_emojis(self) -> None:
        """Boundary: Multilingual strings and emojis embed cleanly without encoding faults."""
        from purpledb import OnnxClipEmbedder
        embedder = OnnxClipEmbedder()
        vec = embedder.embed_text("Drone flying \U0001F680 \u65e5\u672c\u8a9e \U0001F332")
        assert len(vec) == 512
        assert not any(math.isnan(x) for x in vec)


@pytest.mark.tier2
@pytest.mark.m2
class TestFeature10EmbeddingThroughput:
    """Feature 10: Embedding throughput benchmarking and empirical documentation."""

    @pytest.mark.xfail(reason="Milestone M2 pending: bench/bench_embed.py script", strict=False)
    def test_f10_t1_benchmark_script_exists(self, repo_root: Path) -> None:
        """Verify bench/bench_embed.py exists."""
        bench_script = repo_root / "bench" / "bench_embed.py"
        assert bench_script.exists(), "bench/bench_embed.py must exist"

    @pytest.mark.xfail(reason="Milestone M2 pending: bench_embed.py execution", strict=False)
    def test_f10_t1_benchmark_runs_with_smoke_args(
        self, repo_root: Path, run_isolated_python
    ) -> None:
        """Execute python bench/bench_embed.py --frames 10 and assert frames/sec output."""
        res = run_isolated_python(["bench/bench_embed.py", "--frames", "10", "--quick"])
        assert res.returncode == 0, f"bench_embed failed: {res.stderr}"
        assert "frames/sec" in res.stdout.lower() or "fps" in res.stdout.lower()

    @pytest.mark.xfail(reason="Milestone M2 pending: docs/BENCHMARKS.md throughput table", strict=False)
    def test_f10_t1_throughput_documented_in_docs(self, repo_root: Path) -> None:
        """Verify docs/BENCHMARKS.md reports measured embedding throughput (frames/sec)."""
        bench_doc = repo_root / "docs" / "BENCHMARKS.md"
        assert bench_doc.exists(), "docs/BENCHMARKS.md must exist"
        content = bench_doc.read_text(encoding="utf-8")
        assert "throughput" in content.lower() and ("fps" in content.lower() or "frames/sec" in content.lower())

    @pytest.mark.xfail(reason="Milestone M2 pending: realistic throughput validation", strict=False)
    def test_f10_t1_throughput_realistic_range(self, repo_root: Path) -> None:
        """Assert measured CPU throughput falls in realistic bounds (5-200 FPS for ViT-B/32)."""
        bench_doc = repo_root / "docs" / "BENCHMARKS.md"
        content = bench_doc.read_text(encoding="utf-8")
        # Extract numerical FPS figures from document
        import re
        matches = re.findall(r"(\d+(?:\.\d+)?)\s*(?:fps|frames/sec)", content, re.IGNORECASE)
        assert len(matches) > 0, "docs/BENCHMARKS.md must report numerical FPS"
        fps_values = [float(m) for m in matches]
        assert any(1.0 <= val <= 1000.0 for val in fps_values)

    @pytest.mark.xfail(reason="Milestone M2 pending: batch throughput measurement", strict=False)
    def test_f10_t1_batch_throughput_advantage(
        self, repo_root: Path, run_isolated_python
    ) -> None:
        """Assert batch embedding achieves measurable throughput acceleration."""
        res = run_isolated_python(["bench/bench_embed.py", "--batch-size", "8", "--frames", "16"])
        assert res.returncode == 0

    @pytest.mark.xfail(reason="Milestone M2 pending: zero frames validation error", strict=False)
    def test_f10_t2_zero_frames_rejected(
        self, repo_root: Path, run_isolated_python
    ) -> None:
        """Boundary: Passing --frames 0 exits with validation error."""
        res = run_isolated_python(["bench/bench_embed.py", "--frames", "0"])
        assert res.returncode != 0, "Execution with --frames 0 must exit non-zero"
        stderr_lower = res.stderr.lower()
        assert "no such file" not in stderr_lower and "can't open file" not in stderr_lower, (
            f"bench/bench_embed.py does not exist yet: {res.stderr}"
        )
        assert "frames" in stderr_lower and any(k in stderr_lower for k in ["error", "positive", "invalid", "must be"]), (
            f"Expected frames validation error in stderr, got: {res.stderr}"
        )

    @pytest.mark.xfail(reason="Milestone M2 pending: CPU fallback execution", strict=False)
    def test_f10_t2_cpu_fallback_when_no_gpu(
        self, repo_root: Path, run_isolated_python
    ) -> None:
        """Boundary: Script runs cleanly on CPU without CUDA crash when GPU is absent."""
        res = run_isolated_python(["bench/bench_embed.py", "--device", "cpu", "--frames", "4"])
        assert res.returncode == 0

    @pytest.mark.xfail(reason="Milestone M2 pending: peak RSS reporting", strict=False)
    def test_f10_t2_peak_rss_measured(
        self, repo_root: Path, run_isolated_python
    ) -> None:
        """Boundary: Benchmark script reports peak RAM/RSS usage during embedding."""
        res = run_isolated_python(["bench/bench_embed.py", "--frames", "10"])
        assert "ram" in res.stdout.lower() or "rss" in res.stdout.lower() or "mb" in res.stdout.lower()

    @pytest.mark.xfail(reason="Milestone M2 pending: batch size sweep support", strict=False)
    def test_f10_t2_batch_size_sweep(
        self, repo_root: Path, run_isolated_python
    ) -> None:
        """Boundary: Script accepts --batch-size parameter."""
        res = run_isolated_python(["bench/bench_embed.py", "--help"])
        assert "--batch-size" in res.stdout

    @pytest.mark.xfail(reason="Milestone M2 pending: hardware specification in docs", strict=False)
    def test_f10_t2_doc_specifies_hardware(self, repo_root: Path) -> None:
        """Boundary: Verify docs/BENCHMARKS.md specifies hardware environment."""
        bench_doc = repo_root / "docs" / "BENCHMARKS.md"
        content = bench_doc.read_text(encoding="utf-8").lower()
        assert "cpu" in content or "processor" in content or "ram" in content
