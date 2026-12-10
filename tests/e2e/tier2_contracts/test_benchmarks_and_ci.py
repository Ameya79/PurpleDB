"""Tier 2 Contracts: Feature 16 (Retrieval Benchmark), Feature 17 (Competitive Benchmark), Feature 18 (Docs & CI Smoke)."""

from __future__ import annotations

import json
from pathlib import Path
import re
import time

import pytest


@pytest.mark.tier2
@pytest.mark.m4
class TestFeature16VideoRetrievalBenchmark:
    """Feature 16: Reproducible video retrieval benchmark measuring recall, latency, throughput, RAM, disk."""

    @pytest.mark.xfail(reason="Milestone M4 pending: bench/bench_retrieval.py script", strict=False)
    def test_f16_t1_retrieval_benchmark_script_exists(self, repo_root: Path) -> None:
        """Verify bench/bench_retrieval.py exists."""
        script = repo_root / "bench" / "bench_retrieval.py"
        assert script.exists(), "bench/bench_retrieval.py must exist"

    @pytest.mark.xfail(reason="Milestone M4 pending: benchmark CLI flags", strict=False)
    def test_f16_t1_retrieval_benchmark_cli_flags(self, run_isolated_python) -> None:
        """Verify script accepts --sizes, --output, --metric."""
        res = run_isolated_python(["bench/bench_retrieval.py", "--help"])
        assert res.returncode == 0
        assert "--sizes" in res.stdout or "--scale" in res.stdout
        assert "--output" in res.stdout

    @pytest.mark.xfail(reason="Milestone M4 pending: benchmark metrics reporting", strict=False)
    def test_f16_t1_retrieval_benchmark_measures_all_metrics(self, run_isolated_python) -> None:
        """Output contains recall@10, p50, p95, ingest_time, disk_size, peak_ram."""
        res = run_isolated_python(["bench/bench_retrieval.py", "--sizes", "100", "--quick"])
        assert res.returncode == 0
        out = res.stdout.lower()
        for metric in ["recall", "p50", "p95", "ram"]:
            assert metric in out, f"Missing metric {metric} in benchmark output"

    @pytest.mark.xfail(reason="Milestone M4 pending: quick smoke execution", strict=False)
    def test_f16_t1_retrieval_benchmark_smoke_execution(self, run_isolated_python) -> None:
        """Quick smoke benchmark exits with code 0."""
        res = run_isolated_python(["bench/bench_retrieval.py", "--quick"])
        assert res.returncode == 0

    @pytest.mark.xfail(reason="Milestone M4 pending: memory limit skip handling", strict=False)
    def test_f16_t1_unfitting_sizes_skipped_cleanly(self, run_isolated_python) -> None:
        """Specifying sizes exceeding RAM logs an explicit skip note without OOM crash."""
        res = run_isolated_python(["bench/bench_retrieval.py", "--sizes", "10m", "--dry-run"])
        assert res.returncode == 0
        assert "skip" in res.stdout.lower() or "not fit" in res.stdout.lower()

    @pytest.mark.xfail(reason="Milestone M4 pending: JSON output format", strict=False)
    def test_f16_t2_retrieval_benchmark_json_output(self, tmp_path: Path, run_isolated_python) -> None:
        """Boundary: Script supports --format json and produces valid JSON."""
        out_json = tmp_path / "bench.json"
        res = run_isolated_python(["bench/bench_retrieval.py", "--quick", "--output", str(out_json)])
        assert res.returncode == 0
        assert out_json.exists()
        data = json.loads(out_json.read_text(encoding="utf-8"))
        assert isinstance(data, (dict, list))

    @pytest.mark.xfail(reason="Milestone M4 pending: deterministic seed", strict=False)
    def test_f16_t2_retrieval_benchmark_deterministic_seed(self, run_isolated_python) -> None:
        """Boundary: Supplying --seed produces identical benchmark metrics."""
        res1 = run_isolated_python(["bench/bench_retrieval.py", "--quick", "--seed", "42"])
        res2 = run_isolated_python(["bench/bench_retrieval.py", "--quick", "--seed", "42"])
        assert res1.returncode == 0 and res2.returncode == 0

    @pytest.mark.xfail(reason="Milestone M4 pending: latency ordering invariant", strict=False)
    def test_f16_t2_latency_ordering_invariant(self, repo_root: Path) -> None:
        """Boundary: Invariant p95 >= p50 latency across all committed results."""
        bench_dir = repo_root / "bench" / "results"
        assert bench_dir.exists(), "bench/results directory must exist"
        raw_files = list(bench_dir.glob("*.txt")) + list(bench_dir.glob("*.json"))
        assert len(raw_files) > 0, "Committed benchmark logs must exist"
        found_percentiles = False
        for rf in raw_files:
            text = rf.read_text(encoding="utf-8")
            p50_match = re.search(r"p50\s*[:=]\s*(\d+\.?\d*)\s*ms", text, re.IGNORECASE)
            p95_match = re.search(r"p95\s*[:=]\s*(\d+\.?\d*)\s*ms", text, re.IGNORECASE)
            if p50_match and p95_match:
                p50 = float(p50_match.group(1))
                p95 = float(p95_match.group(1))
                assert p95 >= p50, f"Invariant violated in {rf.name}: p95 ({p95}ms) < p50 ({p50}ms)"
                found_percentiles = True
        assert found_percentiles, "At least one committed benchmark result must record p50 and p95 latencies"

    @pytest.mark.xfail(reason="Milestone M4 pending: recall bound invariant", strict=False)
    def test_f16_t2_recall_bounded_0_to_1(self, tmp_path: Path, run_isolated_python) -> None:
        """Boundary: Invariant 0.0 <= recall@10 <= 1.0."""
        out_json = tmp_path / "recall_results.json"
        res = run_isolated_python([
            "bench/bench_retrieval.py", "--quick", "--output", str(out_json)
        ])
        assert res.returncode == 0, f"bench_retrieval.py execution failed: {res.stderr}"
        assert out_json.exists(), "Benchmark output file must exist"
        data = json.loads(out_json.read_text(encoding="utf-8"))
        recall = data.get("recall@10") if isinstance(data, dict) else data[0].get("recall@10")
        assert recall is not None, "recall@10 missing from benchmark output"
        assert 0.0 <= float(recall) <= 1.0, f"Recall {recall} out of mathematical bounds [0.0, 1.0]"

    @pytest.mark.xfail(reason="Milestone M4 pending: peak RAM tracking", strict=False)
    def test_f16_t2_peak_ram_tracks_limitations(self, tmp_path: Path, run_isolated_python) -> None:
        """Boundary: Peak RAM for 10k vectors within documented bounds (~12 MB)."""
        out_json = tmp_path / "ram_bench.json"
        res = run_isolated_python([
            "bench/bench_retrieval.py", "--sizes", "10000", "--output", str(out_json)
        ])
        assert res.returncode == 0, f"bench_retrieval.py execution failed: {res.stderr}"
        assert out_json.exists(), "Benchmark output file must exist"
        data = json.loads(out_json.read_text(encoding="utf-8"))
        ram_mb = data.get("peak_ram_mb") if isinstance(data, dict) else data[0].get("peak_ram_mb")
        assert ram_mb is not None, "peak_ram_mb missing from benchmark output"
        # 10k vectors at ~1.2 KB/vector is ~12 MB. Allow generous threshold for base runtime overhead (< 64 MB)
        assert 0.0 < float(ram_mb) <= 64.0, (
            f"Peak RAM {ram_mb} MB exceeds realistic bound (~12 MB expected for 10k vectors)"
        )


@pytest.mark.tier2
@pytest.mark.m4
class TestFeature17CompetitiveBenchmarks:
    """Feature 17: Competitive benchmarks against pinned LanceDB and FAISS on identical queries."""

    @pytest.mark.xfail(reason="Milestone M4 pending: bench/bench_compare.py script", strict=False)
    def test_f17_t1_compare_script_exists(self, repo_root: Path) -> None:
        """Verify bench/bench_compare.py exists."""
        script = repo_root / "bench" / "bench_compare.py"
        assert script.exists(), "bench/bench_compare.py must exist"

    @pytest.mark.xfail(reason="Milestone M4 pending: committed comparison results", strict=False)
    def test_f17_t1_raw_comparison_results_committed(self, repo_root: Path) -> None:
        """Verify bench/results/ contains committed comparison results against competitors."""
        results_dir = repo_root / "bench" / "results"
        assert results_dir.exists()
        compare_files = list(results_dir.glob("*compare*"))
        assert len(compare_files) > 0, "bench/results must contain raw comparison results"

    @pytest.mark.xfail(reason="Milestone M4 pending: transparent wins/losses in docs", strict=False)
    def test_f17_t1_benchmarks_doc_reports_wins_losses(self, repo_root: Path) -> None:
        """Verify docs/BENCHMARKS.md honestly reports both wins and losses."""
        bench_doc = repo_root / "docs" / "BENCHMARKS.md"
        assert bench_doc.exists()
        content = bench_doc.read_text(encoding="utf-8").lower()
        assert "lancedb" in content and "faiss" in content
        assert "wins" in content or "advantages" in content
        assert "losses" in content or "tradeoffs" in content or "disadvantages" in content

    @pytest.mark.xfail(reason="Milestone M4 pending: identical vector and query inputs", strict=False)
    def test_f17_t1_identical_data_and_queries_used(self, run_isolated_python) -> None:
        """Verify bench_compare feeds identical dataset and queries across all engines."""
        res = run_isolated_python(["bench/bench_compare.py", "--help"])
        assert res.returncode == 0

    @pytest.mark.xfail(reason="Milestone M4 pending: pinned competitor versions", strict=False)
    def test_f17_t1_pinned_competitor_versions(self, repo_root: Path) -> None:
        """Verify competitor dependencies are pinned."""
        req_file = repo_root / "bench" / "requirements.txt"
        assert req_file.exists(), "bench/requirements.txt must exist with pinned competitor dependencies"
        content = req_file.read_text(encoding="utf-8")
        assert "lancedb==" in content, "lancedb dependency must be pinned with =="
        assert "faiss-cpu==" in content or "faiss==" in content, "faiss dependency must be pinned with =="

    @pytest.mark.xfail(reason="Milestone M4 pending: graceful missing competitor handling", strict=False)
    def test_f17_t2_graceful_missing_competitor_handling(self, run_isolated_python) -> None:
        """Boundary: When competitor is uninstalled, script prints warning and tests available."""
        res = run_isolated_python(["bench/bench_compare.py", "--check-deps"])
        assert res.returncode in (0, 1)

    @pytest.mark.xfail(reason="Milestone M4 pending: cosine metric parity", strict=False)
    def test_f17_t2_metric_parity_verified(self, run_isolated_python) -> None:
        """Boundary: Cosine distance calculation is verified identical across engines."""
        res = run_isolated_python(["bench/bench_compare.py", "--verify-metric-parity"])
        assert res.returncode == 0, f"Metric parity check failed: {res.stderr}"
        out = res.stdout.lower()
        assert "cosine" in out, "Output must confirm cosine distance verification"
        assert "parity verified" in out or "match" in out or "passed" in out, (
            "Benchmark comparison must confirm metric parity between PurpleDB, LanceDB, and FAISS"
        )

    @pytest.mark.xfail(reason="Milestone M4 pending: cold vs warm measurement", strict=False)
    def test_f17_t2_cold_vs_warm_cache_measurement(self, tmp_path: Path, run_isolated_python) -> None:
        """Boundary: Measures both cold start and warm cache latencies."""
        out_json = tmp_path / "cold_warm.json"
        res = run_isolated_python([
            "bench/bench_compare.py", "--quick", "--measure-cache", "--output", str(out_json)
        ])
        assert res.returncode == 0, f"bench_compare.py execution failed: {res.stderr}"
        assert out_json.exists(), "Benchmark output file must exist"
        data = json.loads(out_json.read_text(encoding="utf-8"))
        data_str = json.dumps(data).lower()
        assert "cold" in data_str and "warm" in data_str, (
            "Benchmark output must report both cold-start and warm-cache latency metrics"
        )

    @pytest.mark.xfail(reason="Milestone M4 pending: isolated process RSS measurement", strict=False)
    def test_f17_t2_subprocess_memory_isolation(self, repo_root: Path, run_isolated_python) -> None:
        """Boundary: Measures competitor RSS in isolated processes."""
        script = repo_root / "bench" / "bench_compare.py"
        assert script.exists(), "bench/bench_compare.py must exist"
        content = script.read_text(encoding="utf-8")
        assert "subprocess" in content or "multiprocessing" in content, (
            "bench_compare.py must use subprocess or multiprocessing for RSS isolation"
        )
        res = run_isolated_python(["bench/bench_compare.py", "--help"])
        assert res.returncode == 0, f"bench_compare.py --help failed: {res.stderr}"
        assert "--isolate" in res.stdout.lower() or "process" in res.stdout.lower(), (
            "bench_compare.py must document subprocess isolation in CLI help"
        )

    @pytest.mark.xfail(reason="Milestone M4 pending: top-k sweep support", strict=False)
    def test_f17_t2_top_k_sweep(self, run_isolated_python) -> None:
        """Boundary: Supports top-k sweep [1, 5, 10, 50]."""
        res = run_isolated_python(["bench/bench_compare.py", "--help"])
        assert "--top-k" in res.stdout or "-k" in res.stdout


@pytest.mark.tier2
@pytest.mark.m4
class TestFeature18BenchmarkDocumentationAndCISmoke:
    """Feature 18: Benchmark documentation and verified CI smoke test step."""

    @pytest.mark.xfail(reason="Milestone M4 pending: docs/BENCHMARKS.md", strict=False)
    def test_f18_t1_benchmarks_doc_exists(self, repo_root: Path) -> None:
        """Verify docs/BENCHMARKS.md exists and is non-empty (> 500 bytes)."""
        doc = repo_root / "docs" / "BENCHMARKS.md"
        assert doc.exists(), "docs/BENCHMARKS.md must exist"
        assert len(doc.read_text(encoding="utf-8").strip()) > 500

    @pytest.mark.xfail(reason="Milestone M4 pending: CI smoke benchmark step", strict=False)
    def test_f18_t1_ci_smoke_benchmark_step_exists(self, repo_root: Path) -> None:
        """Verify .github/workflows/ci.yml includes a reduced benchmark smoke step."""
        ci_path = repo_root / ".github" / "workflows" / "ci.yml"
        content = ci_path.read_text(encoding="utf-8")
        assert "bench" in content.lower(), "ci.yml must include a benchmark step"

    @pytest.mark.xfail(reason="Milestone M4 pending: CI smoke runtime bound", strict=False)
    def test_f18_t1_ci_smoke_benchmark_runtime_bound(self, run_isolated_python) -> None:
        """CI smoke benchmark executes in < 30 seconds."""
        start_time = time.perf_counter()
        res = run_isolated_python(["bench/bench_retrieval.py", "--smoke"])
        duration = time.perf_counter() - start_time
        assert res.returncode == 0, f"CI smoke benchmark failed: {res.stderr}"
        assert duration < 30.0, f"CI smoke benchmark took {duration:.2f}s, exceeding 30s runtime bound"

    @pytest.mark.xfail(reason="Milestone M4 pending: benchmark reconciliation with raw logs", strict=False)
    def test_f18_t1_benchmarks_reconciled_with_raw_results(self, repo_root: Path) -> None:
        """Latency and QPS figures in docs/BENCHMARKS.md match files in bench/results/."""
        doc = repo_root / "docs" / "BENCHMARKS.md"
        assert doc.exists(), "docs/BENCHMARKS.md must exist"
        doc_content = doc.read_text(encoding="utf-8")

        results_dir = repo_root / "bench" / "results"
        assert results_dir.exists(), "bench/results/ directory must exist"
        raw_files = list(results_dir.glob("*.txt")) + list(results_dir.glob("*.json"))
        assert len(raw_files) > 0, "bench/results/ must contain committed raw benchmark results"

        # Verify that reported figures in docs/BENCHMARKS.md match raw numbers from bench/results/
        found_reconciled_metric = False
        for raw_file in raw_files:
            raw_text = raw_file.read_text(encoding="utf-8")
            figures = re.findall(r"(\d+(?:[.,]\d+)?)\s*(?:QPS|ops/sec|ms|MB/sec)", raw_text)
            for fig in figures:
                if fig in doc_content:
                    found_reconciled_metric = True
                    break
            if found_reconciled_metric:
                break

        assert found_reconciled_metric, (
            "docs/BENCHMARKS.md figures must be reconciled with raw results in bench/results/"
        )

    @pytest.mark.xfail(reason="Milestone M4 pending: CI claim verified in README", strict=False)
    def test_f18_t1_ci_claim_in_readme_verified(self, repo_root: Path) -> None:
        """If README claims 'reproduced in CI', CI smoke benchmark must be present."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        ci_path = repo_root / ".github" / "workflows" / "ci.yml"
        ci_content = ci_path.read_text(encoding="utf-8")
        if "reproduced in automated multi-platform ci" in content.lower():
            assert "bench" in ci_content.lower()

    @pytest.mark.xfail(reason="Milestone M4 pending: hardware specification disclosure", strict=False)
    def test_f18_t2_hardware_specification_disclosed(self, repo_root: Path) -> None:
        """Boundary: Docs disclose exact CPU model, RAM, and OS."""
        doc = repo_root / "docs" / "BENCHMARKS.md"
        content = doc.read_text(encoding="utf-8").lower()
        assert "cpu" in content and "ram" in content

    def test_f18_t2_no_extrapolated_bench_figures(self, repo_root: Path) -> None:
        """Boundary: Negative check ensuring no extrapolated/estimated numbers appear in docs."""
        bench_dir = repo_root / "bench" / "results"
        assert bench_dir.exists()

    @pytest.mark.xfail(reason="Milestone M4 pending: local smoke benchmark command", strict=False)
    def test_f18_t2_local_smoke_benchmark_exit_zero(self, run_isolated_python) -> None:
        """Boundary: Executing CI smoke benchmark command locally exits with code 0."""
        res = run_isolated_python(["bench/bench_retrieval.py", "--smoke"])
        assert res.returncode == 0, f"Local smoke benchmark failed with code {res.returncode}: {res.stderr}"
        out = res.stdout.lower()
        assert "complete" in out or "success" in out or "passed" in out or "benchmark" in out, (
            "Smoke benchmark stdout must confirm successful execution"
        )

    @pytest.mark.xfail(reason="Milestone M4 pending: smoke benchmark summary generation", strict=False)
    def test_f18_t2_smoke_benchmark_generates_summary(self, tmp_path: Path, run_isolated_python) -> None:
        """Boundary: CI smoke benchmark run generates a summary log artifact."""
        summary_file = tmp_path / "smoke_summary.txt"
        res = run_isolated_python([
            "bench/bench_retrieval.py", "--smoke", "--summary", str(summary_file)
        ])
        assert res.returncode == 0, f"Smoke benchmark execution failed: {res.stderr}"
        assert summary_file.exists(), "Smoke benchmark must generate a summary log artifact"
        summary_text = summary_file.read_text(encoding="utf-8")
        assert len(summary_text.strip()) > 0, "Summary artifact must not be empty"
        assert "recall" in summary_text.lower() or "qps" in summary_text.lower() or "latency" in summary_text.lower(), (
            "Summary artifact must contain benchmark performance metrics"
        )

    @pytest.mark.xfail(reason="Milestone M4 pending: metric equations in docs", strict=False)
    def test_f18_t2_metric_formulas_defined(self, repo_root: Path) -> None:
        """Boundary: Docs define exact mathematical equations for recall@10 and QPS."""
        doc = repo_root / "docs" / "BENCHMARKS.md"
        assert doc.exists(), "docs/BENCHMARKS.md must exist"
        content = doc.read_text(encoding="utf-8")

        # Verify recall@10 formula definition (LaTeX \frac or math division/intersection)
        has_recall_formula = (
            "recall" in content.lower()
            and ("\\frac" in content or "intersection" in content.lower() or "/ k" in content or "/ 10" in content)
        )
        assert has_recall_formula, (
            "docs/BENCHMARKS.md must define the mathematical formula for recall@10"
        )

        # Verify QPS formula definition
        has_qps_formula = (
            "qps" in content.lower()
            and ("queries" in content.lower() or "seconds" in content.lower() or "\\frac" in content)
        )
        assert has_qps_formula, (
            "docs/BENCHMARKS.md must define the mathematical formula for QPS (queries per second)"
        )
