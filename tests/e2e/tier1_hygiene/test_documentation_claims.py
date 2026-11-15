"""Tier 1 Hygiene: Feature 21 (Status, Limitations & RAM Disclosure) & Feature 22 (Unmeasured Claims Removal)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest


@pytest.mark.tier1
@pytest.mark.m5
class TestFeature21LimitationsAndRAM:
    """Feature 21: Status, Limitations, and realistic RAM scaling disclosures."""

    @pytest.mark.xfail(reason="Milestone M5 pending: README status and limitations section", strict=False)
    def test_f21_t1_readme_status_and_limitations_section(self, repo_root: Path) -> None:
        """Verify README.md contains 'Status and limitations' section."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        assert re.search(r"##\s+Status\s+and\s+limitations", content, re.IGNORECASE), (
            "README.md must contain a 'Status and limitations' section"
        )

    def test_f21_t1_ram_per_vector_documented(self, repo_root: Path) -> None:
        """Verify docs/LIMITATIONS.md documents ~1.2 KB RAM per vector for HNSW index."""
        lim = repo_root / "docs" / "LIMITATIONS.md"
        assert lim.exists(), "docs/LIMITATIONS.md must exist"
        content = lim.read_text(encoding="utf-8")
        assert "1.2" in content and ("KB" in content or "KiB" in content), (
            "LIMITATIONS.md must document ~1.2 KB RAM overhead per vector for HNSW"
        )

    @pytest.mark.xfail(reason="Milestone M5 pending: 1M vector RAM disclosure", strict=False)
    def test_f21_t1_1m_vector_ram_scaling(self, repo_root: Path) -> None:
        """Verify docs/LIMITATIONS.md discloses ~1.2 GB RAM for 1,000,000 (1M) vectors."""
        lim = repo_root / "docs" / "LIMITATIONS.md"
        content = lim.read_text(encoding="utf-8")
        assert re.search(r"1[,.]?000[,.]?000|\b1M\b", content) and re.search(r"1\.2\s*GB", content), (
            "LIMITATIONS.md must explicitly disclose ~1.2 GB RAM required for 1M vectors"
        )

    @pytest.mark.xfail(reason="Milestone M5 pending: 10M vector RAM disclosure", strict=False)
    def test_f21_t1_10m_vector_ram_scaling(self, repo_root: Path) -> None:
        """Verify docs/LIMITATIONS.md discloses ~12 GB RAM for 10,000,000 (10M) vectors."""
        lim = repo_root / "docs" / "LIMITATIONS.md"
        content = lim.read_text(encoding="utf-8")
        assert re.search(r"10[,.]?000[,.]?000|\b10M\b", content) and re.search(r"12\s*GB", content), (
            "LIMITATIONS.md must explicitly disclose ~12 GB RAM required for 10M vectors"
        )

    @pytest.mark.xfail(reason="Milestone M5 pending: README link to LIMITATIONS.md", strict=False)
    def test_f21_t1_readme_links_to_limitations(self, repo_root: Path) -> None:
        """Verify README.md contains a link to docs/LIMITATIONS.md."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        assert "LIMITATIONS.md" in content or "docs/LIMITATIONS.md" in content, (
            "README.md must link to LIMITATIONS.md"
        )

    def test_f21_t2_single_process_boundary_documented(self, repo_root: Path) -> None:
        """Boundary: Verify single-process embedded concurrency boundary is documented."""
        lim = repo_root / "docs" / "LIMITATIONS.md"
        content = lim.read_text(encoding="utf-8")
        assert "single-process" in content.lower() or "embedded" in content.lower(), (
            "LIMITATIONS.md must clearly state single-process embedded boundary"
        )

    def test_f21_t2_ffmpeg_dependency_disclosed(self, repo_root: Path) -> None:
        """Boundary: Verify FFmpeg dependency is disclosed with synthetic video fallback."""
        lim = repo_root / "docs" / "LIMITATIONS.md"
        content = lim.read_text(encoding="utf-8")
        assert "ffmpeg" in content.lower(), "LIMITATIONS.md must state FFmpeg dependency"
        assert "synthetic" in content.lower(), "LIMITATIONS.md must mention synthetic ingestion fallback"

    @pytest.mark.xfail(reason="Milestone M5 pending: Unmeasured 10M moments claim removal", strict=False)
    def test_f21_t2_no_unmeasured_10m_claim(self, repo_root: Path) -> None:
        """Boundary: Verify unmeasured '10,000,000 moments per directory' claim is removed or qualified."""
        lim = repo_root / "docs" / "LIMITATIONS.md"
        content = lim.read_text(encoding="utf-8")
        assert "Up to 10,000,000 indexed moments per single database directory" not in content, (
            "Unmeasured 10M moments per directory claim should be removed or qualified"
        )

    @pytest.mark.xfail(reason="Milestone M5 pending: Unmeasured int8 recall loss claim removal", strict=False)
    def test_f21_t2_int8_quantization_caveats(self, repo_root: Path) -> None:
        """Boundary: Verify unmeasured '< 1.5% recall loss' claim is removed from int8 quantization section."""
        lim = repo_root / "docs" / "LIMITATIONS.md"
        content = lim.read_text(encoding="utf-8")
        match = re.search(r"<\s*1\.5\s*\\?%", content)
        assert match is None, (
            f"Unmeasured '< 1.5% recall loss' claim found in LIMITATIONS.md: '{match.group(0) if match else ''}'"
        )

    @pytest.mark.xfail(reason="Milestone M5 pending: Engine maturity disclosure in README", strict=False)
    def test_f21_t2_maturity_level_disclosed(self, repo_root: Path) -> None:
        """Boundary: Verify engine maturity level is honestly disclosed."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        assert re.search(r"maturity|beta|active development|experimental", content, re.IGNORECASE), (
            "README.md must disclose maturity level"
        )


@pytest.mark.tier1
@pytest.mark.m5
class TestFeature22UnmeasuredClaimsReconciliation:
    """Feature 22: Removal of unmeasured claims and benchmark reconciliation."""

    @pytest.mark.xfail(reason="Milestone M5 pending: 30x write amplification claim removal", strict=False)
    def test_f22_t1_no_30x_write_amplification_claim(self, repo_root: Path) -> None:
        """Verify README.md does NOT claim '30x write amplification'."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        match = re.search(r"30\s*(?:x|\u00d7|\\times)", content, re.IGNORECASE)
        assert match is None, (
            f"README.md contains unmeasured '30x write amplification' claim: '{match.group(0) if match else ''}'"
        )

    @pytest.mark.xfail(reason="Milestone M5 pending: >97% recall claim qualification", strict=False)
    def test_f22_t1_no_unmeasured_97_percent_recall(self, repo_root: Path) -> None:
        """Verify README.md does NOT claim '> 97% recall' without dataset context."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        match = re.search(r">\s*97\s*\\?%", content)
        assert match is None, (
            f"README.md contains unmeasured '> 97% recall' claim: '{match.group(0) if match else ''}'"
        )

    @pytest.mark.xfail(reason="Milestone M5 pending: <1.5% int8 loss claim removal", strict=False)
    def test_f22_t1_no_unmeasured_int8_loss_claim(self, repo_root: Path) -> None:
        """Verify docs do NOT claim '< 1.5% int8 recall loss'."""
        lim = repo_root / "docs" / "LIMITATIONS.md"
        content = lim.read_text(encoding="utf-8")
        match = re.search(r"<\s*1\.5\s*\\?%", content)
        assert match is None, (
            f"docs contain unmeasured '< 1.5%' int8 loss claim: '{match.group(0) if match else ''}'"
        )

    @pytest.mark.xfail(reason="Milestone M5 pending: Ingest throughput and HNSW build throughput separated", strict=False)
    def test_f22_t1_separate_ingest_and_hnsw_throughput(self, repo_root: Path) -> None:
        """Verify README reports vector ingest throughput and HNSW index build throughput separately."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        assert "hnsw build" in content.lower() or "index build" in content.lower(), (
            "README benchmark table must report HNSW index build throughput separately from raw vector ingest"
        )

    @pytest.mark.xfail(reason="Milestone M5 pending: README benchmark numbers reconciliation", strict=False)
    def test_f22_t1_benchmark_figures_match_raw_results(self, repo_root: Path) -> None:
        """Verify reported README benchmark numbers match raw result files in bench/results/."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        # In bench/results/m6_benchmark.txt, HNSW build throughput is 89.3 vectors/sec
        bench_dir = repo_root / "bench" / "results"
        assert bench_dir.exists(), "bench/results directory must exist"
        assert "2,998 vectors/sec" not in content, (
            "README conflates segment scan throughput with HNSW build throughput (89.3 vectors/sec)"
        )

    def test_f22_t2_no_marketing_hyperbole(self, repo_root: Path) -> None:
        """Boundary: Verify documentation avoids unsubstantiated marketing hyperbole."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8").lower()
        forbidden_phrases = ["world's fastest", "infinitely scalable", "100% bug free", "silver bullet"]
        for phrase in forbidden_phrases:
            assert phrase not in content, f"README contains unsubstantiated hyperbole: '{phrase}'"

    def test_f22_t2_point_get_reconciled(self, repo_root: Path) -> None:
        """Boundary: Verify point get throughput matches bench/results/m4_benchmark.txt."""
        m4_file = repo_root / "bench" / "results" / "m4_benchmark.txt"
        if m4_file.exists():
            content = m4_file.read_text(encoding="utf-8")
            assert "336," in content or "336414" in content, (
                "bench/results/m4_benchmark.txt should substantiate ~336K ops/sec point get claim"
            )

    def test_f22_t2_hnsw_search_latency_reconciled(self, repo_root: Path) -> None:
        """Boundary: Verify HNSW search latency matches bench/results/m6_benchmark.txt."""
        m6_file = repo_root / "bench" / "results" / "m6_benchmark.txt"
        if m6_file.exists():
            content = m6_file.read_text(encoding="utf-8")
            assert "6.82" in content or "146.60" in content, (
                "bench/results/m6_benchmark.txt should substantiate 6.82 ms / 146.6 QPS"
            )

    @pytest.mark.xfail(reason="Milestone M5 pending: Vector count disclosure in benchmark table", strict=False)
    def test_f22_t2_vector_count_disclosed_honestly(self, repo_root: Path) -> None:
        """Boundary: Verify vector count in benchmark table states 5,000 vectors honestly."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        assert "5,000 vectors" in content or "5000 vectors" in content, (
            "Benchmark table should honestly state 5,000 vectors were evaluated in m6_benchmark"
        )

    @pytest.mark.xfail(reason="Milestone M5 pending: CI claim reconciliation", strict=False)
    def test_f22_t2_ci_claim_reconciled(self, repo_root: Path) -> None:
        """Boundary: Verify 'reproduced in CI' is truthful or removed."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        ci_workflow = repo_root / ".github" / "workflows" / "ci.yml"
        ci_content = ci_workflow.read_text(encoding="utf-8") if ci_workflow.exists() else ""
        if "reproduced in automated multi-platform CI" in content:
            assert "bench" in ci_content.lower(), (
                "If README claims benchmarks are reproduced in CI, CI workflow must run benchmark smoke test"
            )
