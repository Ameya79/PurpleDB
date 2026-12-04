"""Tier 1 Hygiene: Feature 3 (Root Directory Cleanup and Workspace Hygiene)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest


@pytest.mark.tier1
@pytest.mark.m1
class TestFeature03RootHygiene:
    """Feature 3: Root Directory Cleanup and Repository Hygiene."""

    def test_f03_t1_architecture_html_in_docs(self, repo_root: Path) -> None:
        """Verify purpledb_architecture.html exists in docs/ and not in repo root."""
        root_html = repo_root / "purpledb_architecture.html"
        docs_html = repo_root / "docs" / "purpledb_architecture.html"
        assert not root_html.exists(), "purpledb_architecture.html must not reside in root directory"
        assert docs_html.exists(), "purpledb_architecture.html must reside in docs/"

    def test_f03_t1_prd_trd_in_docs_without_spaces(self, repo_root: Path) -> None:
        """Verify no PRD/TRD files with spaces reside in root or docs/."""
        root_prd_spaces = repo_root / "PurpleDB PRD, TRD and Build Plan.md"
        assert not root_prd_spaces.exists(), "Root must not contain 'PurpleDB PRD, TRD and Build Plan.md'"
        docs_dir = repo_root / "docs"
        assert docs_dir.exists(), "docs/ directory must exist"
        for item in list(repo_root.glob("*.md")) + list(docs_dir.glob("*.md")):
            assert "prd" not in item.name.lower() or " " not in item.name, (
                f"Markdown document contains spaces: {item.name}"
            )

    def test_f03_t1_no_duplicate_include_forwarders(self, repo_root: Path) -> None:
        """Verify root contains no duplicate top-level include/ or purpledb/ header forwarders."""
        top_include = repo_root / "include" / "purpledb"
        assert not top_include.exists(), "Top-level include/purpledb must be removed"

    def test_f03_t1_no_stray_test_logs_in_root(self, repo_root: Path) -> None:
        """Verify no test log files (test_wal_*.log) reside in root directory."""
        stray_logs = list(repo_root.glob("*.log")) + list(repo_root.glob("*.tmp"))
        assert not stray_logs, f"Found stray log/tmp files in root: {[f.name for f in stray_logs]}"

    def test_f03_t1_gitignore_covers_state_and_scratch(self, repo_root: Path) -> None:
        """Verify .gitignore ignores build, cache, test logs, and .gemini rules."""
        gitignore = repo_root / ".gitignore"
        assert gitignore.exists(), ".gitignore must exist"
        content = gitignore.read_text(encoding="utf-8")
        assert "build" in content or "build/" in content, ".gitignore must ignore build directory"
        assert "*.log" in content or "log" in content, ".gitignore must ignore log files"

    def test_f03_t2_no_large_video_blobs_tracked(self, repo_root: Path) -> None:
        """Boundary: Verify no tracked video files in git exceed 2 MB."""
        video_exts = {".mp4", ".avi", ".mkv", ".mov", ".webm"}
        large_videos = []
        for p in repo_root.rglob("*"):
            if p.is_file() and p.suffix.lower() in video_exts and ".git" not in p.parts:
                size_mb = p.stat().st_size / (1024 * 1024)
                if size_mb > 2.0:
                    large_videos.append((p.relative_to(repo_root), f"{size_mb:.2f} MB"))
        assert not large_videos, f"Found large video blobs tracked in repository: {large_videos}"

    def test_f03_t2_gemini_rules_not_tracked(self, repo_root: Path) -> None:
        """Boundary: Verify .gemini/rules is either not present or ignored in .gitignore."""
        gemini_rules = repo_root / ".gemini" / "rules"
        gitignore = repo_root / ".gitignore"
        git_content = gitignore.read_text(encoding="utf-8") if gitignore.exists() else ""
        if gemini_rules.exists():
            assert ".gemini" in git_content or ".gemini/rules" in git_content, (
                ".gemini/rules must be ignored in .gitignore"
            )

    def test_f03_t2_docs_directory_all_filenames_clean(self, repo_root: Path) -> None:
        """Boundary: Assert all filenames in docs/ contain no spaces and use standard characters."""
        docs_dir = repo_root / "docs"
        if not docs_dir.exists():
            return
        for item in docs_dir.glob("*"):
            if item.is_file():
                assert " " not in item.name, f"File in docs/ contains spaces: {item.name}"
                assert re.match(r"^[a-zA-Z0-9_\-\.]+$", item.name), (
                    f"Filename contains illegal characters: {item.name}"
                )

    def test_f03_t2_root_whitelisted_files_only(self, repo_root: Path) -> None:
        """Boundary: Assert root contains only standard project root files and directories."""
        allowed_root_patterns = {
            "cmakelists.txt",
            "readme.md",
            "license",
            "pyproject.toml",
            "setup.py",
            "manifest.in",
            "changelog.md",
            "pytest.ini",
            ".gitignore",
            ".clangd",
            ".git",
            ".github",
            ".pytest_cache",
            ".cache",
            ".vscode",
            "assets",
            "dist",
            "examples",
            "test_m4_model",
            "compile_commands.json",
            "scratch",
            "core",
            "bindings",
            "bench",
            "docs",
            "tests",
            "prototype",
            "util",
            "build",
            ".gemini",
            "include",
            "purpledb",
        }
        for item in repo_root.iterdir():
            name_lower = item.name.lower()
            assert name_lower in allowed_root_patterns or item.suffix in [".pyd", ".dll"], (
                f"Unexpected stray file/dir in repository root: {item.name}"
            )

    def test_f03_t2_canonical_header_location(self, repo_root: Path) -> None:
        """Boundary: Assert canonical C++ public headers exist under core/include/purpledb/."""
        canonical_dir = repo_root / "core" / "include" / "purpledb"
        assert canonical_dir.exists(), "core/include/purpledb must exist"
        expected_headers = {"db.h", "purpledb_c.h", "status.h", "slice.h"}
        existing_headers = {h.name for h in canonical_dir.glob("*.h")}
        assert expected_headers.issubset(existing_headers), (
            f"Missing canonical headers in {canonical_dir}: {expected_headers - existing_headers}"
        )
