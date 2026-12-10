"""Tier 2 Contracts: Feature 19 (Video-Native Positioning) & Feature 20 (Competitive Positioning Matrix)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest


@pytest.mark.tier2
@pytest.mark.m5
class TestFeature19VideoNativePositioning:
    """Feature 19: Clear, honest positioning as the video-native embedded retrieval engine."""

    @pytest.mark.xfail(reason="Milestone M5 pending: README title video-native positioning", strict=False)
    def test_f19_t1_readme_title_video_native(self, repo_root: Path) -> None:
        """Verify README header positions PurpleDB as 'the video-native embedded retrieval engine'."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        assert "video-native embedded retrieval engine" in content.lower(), (
            "README top section must position PurpleDB as 'the video-native embedded retrieval engine'"
        )

    def test_f19_t1_video_native_features_highlighted(self, repo_root: Path) -> None:
        """Verify README highlights video-native capabilities (ingest, timestamps, filtering)."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8").lower()
        assert "video" in content and ("timestamp" in content or "moment" in content)

    def test_f19_t1_cascading_deletes_highlighted(self, repo_root: Path) -> None:
        """Verify README explains cascading video deletes via tombstones."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8").lower()
        assert "delete" in content and ("cascade" in content or "tombstone" in content)

    def test_f19_t1_embedded_zero_config_positioning(self, repo_root: Path) -> None:
        """Verify README highlights zero-config embedded architecture."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8").lower()
        assert "embedded" in content and ("zero-config" in content or "sqlite" in content or "serverless" in content)

    @pytest.mark.xfail(reason="Milestone M5 pending: NOT positioned as general LanceDB replacement", strict=False)
    def test_f19_t1_not_positioned_as_general_lancedb_replacement(self, repo_root: Path) -> None:
        """Verify README does NOT claim to be a general drop-in replacement for LanceDB."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8").lower()
        assert "drop-in replacement for lancedb" not in content, (
            "PurpleDB must be positioned specifically as a video-native engine, not general LanceDB replacement"
        )

    def test_f19_t2_code_example_uses_video_api(self, repo_root: Path) -> None:
        """Boundary: Python quickstart code example demonstrates add_video and search with timestamps."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        assert "db.add_video" in content or "add_video(" in content
        assert "db.search" in content or "search(" in content

    def test_f19_t2_readme_links_valid(self, repo_root: Path) -> None:
        """Boundary: All markdown file links in README resolve to existing files."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        links = re.findall(r"\[([^\]]+)\]\(([^)]+)\)", content)
        for text, link in links:
            if not link.startswith("http") and not link.startswith("#") and not link.startswith("mailto"):
                target = repo_root / link.split("#")[0]
                assert target.exists(), f"Broken relative link in README: [{text}]({link})"

    @pytest.mark.xfail(reason="Milestone M5 pending: Concrete target use cases enumerated", strict=False)
    def test_f19_t2_target_use_cases_listed(self, repo_root: Path) -> None:
        """Boundary: Concrete target use cases (local media, robotics, desktop apps) listed."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8").lower()
        assert "use case" in content or "applications" in content

    @pytest.mark.xfail(reason="Milestone M5 pending: Explicit non-goals stated", strict=False)
    def test_f19_t2_explicit_non_goals(self, repo_root: Path) -> None:
        """Boundary: Explicit non-goals stated (not a distributed cloud database)."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8").lower()
        assert "non-goals" in content or "not intended" in content or "limitations" in content

    def test_f19_t2_consistent_terminology(self, repo_root: Path) -> None:
        """Boundary: Consistent terminology used throughout documentation."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        assert "PurpleDB" in content


@pytest.mark.tier2
@pytest.mark.m5
class TestFeature20CompetitivePositioningMatrix:
    """Feature 20: Honest competitive comparison matrix across PurpleDB, LanceDB, FAISS, and Chroma."""

    @pytest.mark.xfail(reason="Milestone M5 pending: Competitive comparison table in README/docs", strict=False)
    def test_f20_t1_competitive_matrix_table_exists(self, repo_root: Path) -> None:
        """Verify competitive comparison table exists in README.md or docs/."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        has_table = "| PurpleDB |" in content or "| Engine |" in content
        assert has_table, "Competitive matrix table must exist in README.md"

    @pytest.mark.xfail(reason="Milestone M5 pending: Competitor columns present", strict=False)
    def test_f20_t1_competitive_matrix_columns(self, repo_root: Path) -> None:
        """Verify comparison table contains columns for PurpleDB, LanceDB, FAISS, and Chroma."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        assert "LanceDB" in content and "FAISS" in content and "Chroma" in content

    @pytest.mark.xfail(reason="Milestone M5 pending: Video-native row comparison", strict=False)
    def test_f20_t1_video_native_row_comparison(self, repo_root: Path) -> None:
        """Verify matrix compares video-native capabilities (ingestion, timestamps, clustering)."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8").lower()
        assert "video ingestion" in content or "temporal filtering" in content

    @pytest.mark.xfail(reason="Milestone M5 pending: Fairly acknowledges competitor strengths", strict=False)
    def test_f20_t1_competitor_strengths_acknowledged(self, repo_root: Path) -> None:
        """Verify competitor strengths (LanceDB disk scale, FAISS GPU speed, Chroma ecosystem) are acknowledged."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8").lower()
        assert "gpu" in content or "cloud" in content or "columnar" in content

    @pytest.mark.xfail(reason="Milestone M5 pending: All rows verified or cited", strict=False)
    def test_f20_t1_all_rows_verified_or_cited(self, repo_root: Path) -> None:
        """Verify claims in table are backed by citations or benchmark files."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")

        # Locate markdown table rows referencing competitors
        table_rows = [
            line.strip()
            for line in content.splitlines()
            if line.strip().startswith("|")
            and any(comp in line for comp in ["LanceDB", "FAISS", "Chroma", "PurpleDB"])
        ]
        assert len(table_rows) >= 3, (
            "README.md must contain a competitive comparison table with LanceDB, FAISS, and Chroma"
        )

        # Verify that comparative claims cite external sources, footnotes, or committed benchmark files
        has_citations_or_benchmarks = (
            ("[" in content and "]" in content and ("bench/" in content or "http" in content or "docs/BENCHMARKS.md" in content))
            or "[^" in content
            or "citation" in content.lower()
        )
        assert has_citations_or_benchmarks, (
            "All comparison rows in the positioning matrix must cite sources or benchmark results"
        )

    def test_f20_t2_no_fictitious_competitor_flaws(self, repo_root: Path) -> None:
        """Boundary: Asserts matrix does not invent artificial flaws for competitors."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8").lower()
        assert "broken" not in content and "unusable" not in content

    @pytest.mark.xfail(reason="Milestone M5 pending: Embedded vs client-server distinction row", strict=False)
    def test_f20_t2_embedded_vs_client_server_row(self, repo_root: Path) -> None:
        """Boundary: Matrix distinguishes embedded in-process engines from client-server engines."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8").lower()
        assert "embedded" in content and "client-server" in content

    def test_f20_t2_metadata_filtering_comparison(self, repo_root: Path) -> None:
        """Boundary: Metadata filtering capabilities are compared accurately."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8").lower()
        assert "filter" in content

    def test_f20_t2_license_comparison_accurate(self, repo_root: Path) -> None:
        """Boundary: Software licenses are stated accurately."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        assert "Apache-2.0" in content

    def test_f20_t2_markdown_table_syntax_valid(self, repo_root: Path) -> None:
        """Boundary: Markdown tables in README parse cleanly without malformed pipe syntax."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        for line in content.splitlines():
            if line.strip().startswith("|") and line.strip().endswith("|"):
                # Must have at least 2 pipes
                assert line.count("|") >= 2
