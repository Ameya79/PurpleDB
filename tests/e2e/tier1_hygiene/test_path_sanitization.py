"""Tier 1 Hygiene: Feature 2 (Absolute Path Elimination)."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

FORBIDDEN_PATTERNS = [
    re.compile(r"file:///c:/users/", re.IGNORECASE),
    re.compile(r"c:[/\\]users[/\\]vinay", re.IGNORECASE),
    re.compile(r"/home/vinay", re.IGNORECASE),
    re.compile(r"/Users/vinay", re.IGNORECASE),
]

IGNORED_DIRS = {
    ".git",
    ".pytest_cache",
    "__pycache__",
    "build",
    "bin",
    "out",
    "dist",
    "node_modules",
    ".agents",
    "scratch",
}

IGNORED_FILES = {
    "compile_commands.json",
    "test_path_sanitization.py",
}


def scan_file_for_forbidden_paths(file_path: Path) -> list[tuple[int, str]]:
    """Helper to scan a file for forbidden absolute developer paths."""
    violations: list[tuple[int, str]] = []
    try:
        content = file_path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return violations

    for line_no, line in enumerate(content.splitlines(), start=1):
        for pat in FORBIDDEN_PATTERNS:
            if pat.search(line):
                violations.append((line_no, line.strip()))
                break
    return violations


@pytest.mark.tier1
@pytest.mark.m1
class TestFeature02PathSanitization:
    """Feature 2: Elimination of absolute local developer paths across repository."""

    def test_f02_t1_readme_no_file_uri(self, repo_root: Path) -> None:
        """Verify README.md contains 0 instances of file:/// URIs."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        assert "file:///" not in content, "README.md contains forbidden 'file:///' URI"

    def test_f02_t1_readme_purpledb_c_link_relative(self, repo_root: Path) -> None:
        """Verify link to purpledb_c.h in README.md is relative."""
        readme = repo_root / "README.md"
        content = readme.read_text(encoding="utf-8")
        assert "core/include/purpledb/purpledb_c.h" in content, (
            "README.md must reference purpledb_c.h via relative path 'core/include/purpledb/purpledb_c.h'"
        )

    def test_f02_t1_core_sources_no_hardcoded_user_paths(self, repo_root: Path) -> None:
        """Verify core/ sources contain no machine-specific user paths."""
        core_dir = repo_root / "core"
        violations = []
        for p in core_dir.rglob("*"):
            if p.is_file() and p.suffix in [".cc", ".h", ".cpp", ".hpp"]:
                v = scan_file_for_forbidden_paths(p)
                if v:
                    violations.append((p.relative_to(repo_root), v))
        assert not violations, f"Found hardcoded user paths in core/: {violations}"

    def test_f02_t1_bindings_no_hardcoded_paths(self, repo_root: Path) -> None:
        """Verify bindings/ contain no hardcoded user paths."""
        bindings_dir = repo_root / "bindings"
        violations = []
        for p in bindings_dir.rglob("*"):
            if p.is_file() and p.suffix in [".py", ".cc", ".h", ".pyi"]:
                v = scan_file_for_forbidden_paths(p)
                if v:
                    violations.append((p.relative_to(repo_root), v))
        assert not violations, f"Found hardcoded user paths in bindings/: {violations}"

    def test_f02_t1_clangd_config_relative(self, repo_root: Path) -> None:
        """Verify .clangd contains no hardcoded absolute developer directories."""
        clangd_file = repo_root / ".clangd"
        if clangd_file.exists():
            violations = scan_file_for_forbidden_paths(clangd_file)
            assert not violations, f"Found hardcoded user paths in .clangd: {violations}"

    def test_f02_t2_bench_scripts_no_dev_paths(self, repo_root: Path) -> None:
        """Boundary: Verify bench/ scripts do not contain hardcoded developer paths."""
        bench_dir = repo_root / "bench"
        if not bench_dir.exists():
            return
        violations = []
        for p in bench_dir.rglob("*"):
            if p.is_file() and p.suffix in [".py", ".cc", ".h", ".sh"]:
                v = scan_file_for_forbidden_paths(p)
                if v:
                    violations.append((p.relative_to(repo_root), v))
        assert not violations, f"Found hardcoded user paths in bench/: {violations}"

    def test_f02_t2_cmake_no_absolute_system_roots(self, repo_root: Path) -> None:
        """Boundary: Verify CMake files do not hardcode machine-specific developer roots."""
        cmake_files = list(repo_root.glob("CMakeLists.txt")) + list(
            (repo_root / "cmake").glob("*.cmake")
        )
        violations = []
        for cm in cmake_files:
            if cm.exists():
                v = scan_file_for_forbidden_paths(cm)
                if v:
                    violations.append((cm.relative_to(repo_root), v))
        assert not violations, f"Found hardcoded paths in CMake files: {violations}"

    def test_f02_t2_case_insensitive_path_scan(self, repo_root: Path) -> None:
        """Boundary: Full case-insensitive scan of tracked text files."""
        violations = []
        text_exts = {".md", ".py", ".cc", ".h", ".txt", ".toml", ".yml", ".yaml", ".json", ".ini"}
        for root, dirs, files in os.walk(repo_root):
            dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]
            for file in files:
                if file in IGNORED_FILES:
                    continue
                p = Path(root) / file
                if p.suffix.lower() in text_exts:
                    v = scan_file_for_forbidden_paths(p)
                    if v:
                        violations.append((p.relative_to(repo_root), v))
        assert not violations, f"Case-insensitive scan found path leaks: {violations}"

    def test_f02_t2_docs_no_hardcoded_env_paths(self, repo_root: Path) -> None:
        """Boundary: Verify docs/ directory contains zero hardcoded developer paths."""
        docs_dir = repo_root / "docs"
        if not docs_dir.exists():
            return
        violations = []
        for doc in docs_dir.glob("*.md"):
            v = scan_file_for_forbidden_paths(doc)
            if v:
                violations.append((doc.relative_to(repo_root), v))
        assert not violations, f"Found hardcoded paths in docs/: {violations}"

    def test_f02_t2_portability_in_temp_clone(self, repo_root: Path) -> None:
        """Boundary: Ensure all include directives and internal references use relative paths."""
        header_dir = repo_root / "core" / "include" / "purpledb"
        if not header_dir.exists():
            return
        for h in header_dir.glob("*.h"):
            content = h.read_text(encoding="utf-8")
            # Should not include using absolute paths
            for line in content.splitlines():
                if line.strip().startswith("#include"):
                    assert "C:" not in line and "Users" not in line, (
                        f"Non-portable include directive in {h.name}: {line}"
                    )
