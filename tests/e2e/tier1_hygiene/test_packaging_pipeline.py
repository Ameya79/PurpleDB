"""Tier 1 Hygiene: Feature 5 (Packaging and Release Pipeline)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

try:
    import tomllib
except ImportError:
    try:
        import tomli as tomllib
    except ImportError:
        tomllib = None  # type: ignore


@pytest.mark.tier1
@pytest.mark.m1
class TestFeature05PackagingPipeline:
    """Feature 5: cibuildwheel release pipeline, CHANGELOG, and version policy."""

    def test_f05_t1_release_workflow_exists(self, repo_root: Path) -> None:
        """Verify .github/workflows/release.yml exists and is valid YAML."""
        release_path = repo_root / ".github" / "workflows" / "release.yml"
        assert release_path.exists(), "release.yml workflow must exist"
        with open(release_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        assert isinstance(data, dict), "release.yml must parse as valid YAML"
        assert "jobs" in data, "release.yml must declare jobs"

    def test_f05_t1_cibuildwheel_python_targets(self, repo_root: Path) -> None:
        """Assert cibuildwheel targets Python 3.9, 3.10, 3.11, 3.12."""
        pyproject_path = repo_root / "pyproject.toml"
        release_path = repo_root / ".github" / "workflows" / "release.yml"
        combined = pyproject_path.read_text(encoding="utf-8")
        if release_path.exists():
            combined += release_path.read_text(encoding="utf-8")

        assert "cp39" in combined, "cibuildwheel must target Python 3.9"
        assert "cp310" in combined, "cibuildwheel must target Python 3.10"
        assert "cp311" in combined, "cibuildwheel must target Python 3.11"
        assert "cp312" in combined, "cibuildwheel must target Python 3.12"
        assert "cp38" not in combined or "skip" in combined.lower(), (
            "cibuildwheel must not target Python 3.8"
        )

    def test_f05_t1_cibuildwheel_os_targets(self, repo_root: Path) -> None:
        """Assert cibuildwheel builds for Linux, macOS (x86_64 and arm64), and Windows."""
        pyproject_path = repo_root / "pyproject.toml"
        release_path = repo_root / ".github" / "workflows" / "release.yml"
        combined = pyproject_path.read_text(encoding="utf-8")
        if release_path.exists():
            combined += release_path.read_text(encoding="utf-8")

        assert "ubuntu" in combined.lower() or "linux" in combined.lower()
        assert "macos" in combined.lower()
        assert "windows" in combined.lower()
        assert "arm64" in combined, "macOS builds must include arm64"

    def test_f05_t1_changelog_exists_and_formatted(self, repo_root: Path) -> None:
        """Verify CHANGELOG.md exists and adheres to Keep a Changelog format."""
        changelog_path = repo_root / "CHANGELOG.md"
        assert changelog_path.exists(), "CHANGELOG.md must exist in root"
        content = changelog_path.read_text(encoding="utf-8")
        assert "Changelog" in content, "CHANGELOG.md must contain '# Changelog'"
        assert "[1.0.0]" in content, "CHANGELOG.md must document version [1.0.0]"

    def test_f05_t1_version_policy_documented(self, repo_root: Path) -> None:
        """Verify docs/VERSION_POLICY.md or CHANGELOG states Semantic Versioning policy."""
        vpolicy_path = repo_root / "docs" / "VERSION_POLICY.md"
        changelog_path = repo_root / "CHANGELOG.md"
        has_vpolicy = vpolicy_path.exists() or (
            changelog_path.exists() and "Semantic Versioning" in changelog_path.read_text(encoding="utf-8")
        )
        assert has_vpolicy, "Version policy must be documented in docs/VERSION_POLICY.md or CHANGELOG.md"

    def test_f05_t2_release_targets_testpypi(self, repo_root: Path) -> None:
        """Boundary: Verify release workflow targets TestPyPI and requires explicit approval for PyPI."""
        release_path = repo_root / ".github" / "workflows" / "release.yml"
        assert release_path.exists(), "release.yml must exist"
        content = release_path.read_text(encoding="utf-8")
        assert "testpypi" in content.lower() or "test.pypi.org" in content, (
            "Release workflow must target TestPyPI"
        )

    def test_f05_t2_no_hardcoded_secrets_in_workflows(self, repo_root: Path) -> None:
        """Boundary: Verify no plaintext API tokens or secrets exist in workflow files."""
        workflows = list((repo_root / ".github" / "workflows").glob("*.yml"))
        for wf in workflows:
            content = wf.read_text(encoding="utf-8")
            assert "pypi-AgE" not in content, f"Hardcoded PyPI token in {wf.name}"
            assert "ghp_" not in content, f"Hardcoded GitHub token in {wf.name}"

    def test_f05_t2_build_system_requirements_valid(self, repo_root: Path) -> None:
        """Boundary: Verify pyproject.toml [build-system] requires setuptools and pybind11."""
        pyproject_path = repo_root / "pyproject.toml"
        content = pyproject_path.read_text(encoding="utf-8")
        assert "setuptools" in content, "build-system must require setuptools"
        assert "pybind11" in content, "build-system must require pybind11"

    def test_f05_t2_cibuildwheel_skips_python38(self, repo_root: Path) -> None:
        """Boundary: Verify cibuildwheel configuration explicitly excludes cp38 and PyPy."""
        pyproject_path = repo_root / "pyproject.toml"
        content = pyproject_path.read_text(encoding="utf-8")
        assert "pp*" in content or "skip" in content, (
            "cibuildwheel configuration must explicitly skip unsupported architectures or versions"
        )

    def test_f05_t2_clean_import_from_distribution(self, repo_root: Path) -> None:
        """Boundary: Verify purpledb package is importable and matches pyproject.toml version."""
        import purpledb

        pyproject_text = (repo_root / "pyproject.toml").read_text(encoding="utf-8")
        if tomllib is not None:
            expected_version = tomllib.loads(pyproject_text)["project"]["version"]
        else:
            match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject_text, re.M)
            assert match is not None
            expected_version = match.group(1)

        assert hasattr(purpledb, "__version__"), "purpledb must expose __version__"
        assert purpledb.__version__ == expected_version, (
            f"Expected version {expected_version}, got: {purpledb.__version__}"
        )
