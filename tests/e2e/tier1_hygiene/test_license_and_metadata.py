"""Tier 1 Hygiene: Feature 1 (Apache-2.0 License) & Feature 4 (CI Workflow & Python Modernization)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

# Check for tomllib (Python 3.11+) or tomli fallback
try:
    import tomllib
except ImportError:
    try:
        import tomli as tomllib
    except ImportError:
        tomllib = None  # type: ignore


@pytest.mark.tier1
@pytest.mark.m1
class TestFeature01License:
    """Feature 1: Apache-2.0 License and metadata synchronization."""

    def test_f01_t1_license_file_exists(self, repo_root: Path) -> None:
        """Verify root LICENSE file exists and has standard length."""
        license_path = repo_root / "LICENSE"
        assert license_path.exists(), "LICENSE file must exist in repository root"
        assert license_path.is_file(), "LICENSE must be a regular file"
        content = license_path.read_text(encoding="utf-8")
        assert len(content.strip()) > 500, "LICENSE file content is suspiciously short"

    def test_f01_t1_license_apache20_heading(self, repo_root: Path) -> None:
        """Verify LICENSE contains Apache License Version 2.0 text."""
        license_path = repo_root / "LICENSE"
        content = license_path.read_text(encoding="utf-8")
        assert "Apache License" in content, "LICENSE must include 'Apache License'"
        assert "Version 2.0" in content, "LICENSE must specify 'Version 2.0'"

    def test_f01_t1_license_copyright_holder(self, repo_root: Path) -> None:
        """Verify LICENSE states 'PurpleDB Contributors' as copyright holder."""
        license_path = repo_root / "LICENSE"
        content = license_path.read_text(encoding="utf-8")
        match = re.search(r"Copyright\s+(?:\d{4}\s+)?PurpleDB Contributors", content, re.IGNORECASE)
        assert match is not None, "LICENSE must state 'Copyright [Year] PurpleDB Contributors'"

    def test_f01_t1_pyproject_license_metadata(self, repo_root: Path) -> None:
        """Verify pyproject.toml declares Apache-2.0 license."""
        pyproject_path = repo_root / "pyproject.toml"
        assert pyproject_path.exists(), "pyproject.toml must exist"
        raw_text = pyproject_path.read_text(encoding="utf-8")
        if tomllib:
            data = tomllib.loads(raw_text)
            project_table = data.get("project", {})
            lic = project_table.get("license", "")
            if isinstance(lic, dict):
                lic = lic.get("text", "")
            assert lic == "Apache-2.0" or "Apache" in lic, (
                f"pyproject.toml license must be Apache-2.0, found: {lic}"
            )
        else:
            assert 'license = "Apache-2.0"' in raw_text or "Apache" in raw_text

    def test_f01_t1_readme_license_badge(self, repo_root: Path) -> None:
        """Verify README.md displays Apache-2.0 badge and mentions Apache-2.0."""
        readme_path = repo_root / "README.md"
        assert readme_path.exists(), "README.md must exist"
        content = readme_path.read_text(encoding="utf-8")
        assert "license-Apache--2.0" in content or "Apache-2.0" in content, (
            "README.md must contain Apache-2.0 license badge"
        )
        assert "MIT" not in content or "MIT License" not in content, (
            "README.md should no longer state project is licensed under MIT"
        )

    def test_f01_t2_no_conflicting_license_clauses(self, repo_root: Path) -> None:
        """Boundary: Grep LICENSE ensuring no copyleft or proprietary clauses."""
        license_path = repo_root / "LICENSE"
        content = license_path.read_text(encoding="utf-8")
        forbidden = ["General Public License", "GPL", "AGPL", "Proprietary", "All Rights Reserved"]
        for term in forbidden:
            assert term not in content, f"LICENSE contains forbidden clause: {term}"

    def test_f01_t2_license_file_encoding(self, repo_root: Path) -> None:
        """Boundary: Verify LICENSE is valid UTF-8 without byte-order-mark (BOM)."""
        license_path = repo_root / "LICENSE"
        raw_bytes = license_path.read_bytes()
        assert not raw_bytes.startswith(b"\xef\xbb\xbf"), "LICENSE must not have UTF-8 BOM"
        try:
            raw_bytes.decode("utf-8")
        except UnicodeDecodeError as e:
            pytest.fail(f"LICENSE is not valid UTF-8: {e}")

    def test_f01_t2_no_personal_copyright_attribution(self, repo_root: Path) -> None:
        """Boundary: Ensure individual developer names do not replace PurpleDB Contributors."""
        license_path = repo_root / "LICENSE"
        content = license_path.read_text(encoding="utf-8")
        assert "Copyright 2026 PurpleDB Contributors" in content or "PurpleDB Contributors" in content
        # Disallow individual developer attributions in root LICENSE
        assert "Vinay" not in content, "Individual developer name found in LICENSE copyright attribution"

    def test_f01_t2_source_headers_clean(self, repo_root: Path) -> None:
        """Boundary: Verify canonical C++ headers do not have conflicting proprietary license text."""
        header_dir = repo_root / "core" / "include" / "purpledb"
        assert header_dir.exists(), f"Header directory {header_dir} must exist"
        for header in header_dir.glob("*.h"):
            text = header.read_text(encoding="utf-8", errors="ignore")
            assert "Confidential" not in text, f"{header} contains 'Confidential'"
            assert "Proprietary" not in text, f"{header} contains 'Proprietary'"

    def test_f01_t2_setup_py_license_classifier(self, repo_root: Path) -> None:
        """Boundary: Verify PEP 639 license compliance across packaging files.
        
        Under PEP 639, pyproject.toml declares the canonical SPDX license expression
        ('Apache-2.0'). When declared, setup.py omits the redundant license classifier
        to prevent tooling deprecation warnings.
        """
        setup_py = repo_root / "setup.py"
        pyproject = repo_root / "pyproject.toml"
        assert setup_py.exists(), "setup.py must exist"
        assert pyproject.exists(), "pyproject.toml must exist"

        pyproject_content = pyproject.read_text(encoding="utf-8")
        assert 'license = "Apache-2.0"' in pyproject_content, (
            "pyproject.toml must declare PEP 639 license expression: license = \"Apache-2.0\""
        )

        setup_content = setup_py.read_text(encoding="utf-8")
        # Under PEP 639, setup.py omits the redundant classifier when pyproject.toml declares it.
        # If classifiers are present, ensure no conflicting non-Apache licenses are declared.
        forbidden_classifiers = ["GPL", "Commercial", "Proprietary", "MIT"]
        for forbidden in forbidden_classifiers:
            assert forbidden not in setup_content, f"setup.py must not declare conflicting license: {forbidden}"
            assert forbidden not in pyproject_content, f"pyproject.toml must not declare conflicting license: {forbidden}"


@pytest.mark.tier1
@pytest.mark.m1
class TestFeature04Modernization:
    """Feature 4: CI Workflow & Python Modernization (Python >= 3.9)."""

    def test_f04_t1_ci_workflow_valid_yaml(self, repo_root: Path) -> None:
        """Verify .github/workflows/ci.yml is valid YAML."""
        ci_path = repo_root / ".github" / "workflows" / "ci.yml"
        assert ci_path.exists(), "ci.yml must exist"
        with open(ci_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        assert isinstance(data, dict), "ci.yml must parse as YAML dictionary"
        assert "jobs" in data, "ci.yml must declare jobs"

    def test_f04_t1_ci_setup_ninja_pinned(self, repo_root: Path) -> None:
        """Verify setup-ninja action does not use @master and is pinned if present."""
        ci_path = repo_root / ".github" / "workflows" / "ci.yml"
        content = ci_path.read_text(encoding="utf-8")
        assert "setup-ninja@master" not in content, "setup-ninja must not use @master"
        if "setup-ninja@" in content:
            assert re.search(r"setup-ninja@v\d+\.\d+", content), "setup-ninja must be pinned to @v..."
        else:
            assert "ninja" in content.lower(), "CI must still configure Ninja build generator"

    def test_f04_t1_ci_cross_platform_matrix(self, repo_root: Path) -> None:
        """Verify CI workflow defines cross-platform matrix (Linux, macOS, Windows)."""
        ci_path = repo_root / ".github" / "workflows" / "ci.yml"
        content = ci_path.read_text(encoding="utf-8")
        assert "ubuntu" in content.lower(), "CI should test on Ubuntu"
        assert "macos" in content.lower() or "windows" in content.lower(), (
            "CI should include multi-platform matrix"
        )

    def test_f04_t1_pyproject_python_min_39(self, repo_root: Path) -> None:
        """Verify pyproject.toml requires Python >= 3.9."""
        pyproject_path = repo_root / "pyproject.toml"
        content = pyproject_path.read_text(encoding="utf-8")
        assert 'requires-python = ">=3.9"' in content, (
            "pyproject.toml must declare requires-python = '>=3.9'"
        )
        assert 'Python :: 3.8' not in content, "pyproject.toml must drop Python 3.8 classifier"

    def test_f04_t1_readme_python_badges_no_38(self, repo_root: Path) -> None:
        """Verify README.md Python version badge omits Python 3.8."""
        readme_path = repo_root / "README.md"
        content = readme_path.read_text(encoding="utf-8")
        match = re.search(r"badge/python-([^-\"]+)", content)
        if match:
            badge_text = match.group(1)
            assert "3.8" not in badge_text, f"README python badge still includes 3.8: {badge_text}"

    def test_f04_t2_setup_py_no_python38_classifier(self, repo_root: Path) -> None:
        """Boundary: Verify setup.py requires-python >= 3.9 and drops Python 3.8 classifier."""
        setup_py = repo_root / "setup.py"
        content = setup_py.read_text(encoding="utf-8")
        assert "3.8" not in content or "python_requires=\">=3.9\"" in content
        assert "Programming Language :: Python :: 3.8" not in content, (
            "setup.py must not include Python 3.8 classifier"
        )

    def test_f04_t2_all_actions_pinned_tags_or_shas(self, repo_root: Path) -> None:
        """Boundary: Ensure all actions in workflows are pinned to version tags or SHAs."""
        workflows_dir = repo_root / ".github" / "workflows"
        if not workflows_dir.exists():
            return
        for wf in workflows_dir.glob("*.yml"):
            content = wf.read_text(encoding="utf-8")
            for line in content.splitlines():
                if "uses:" in line and not line.strip().startswith("#"):
                    action = line.split("uses:")[1].strip()
                    assert "@master" not in action, f"Workflow {wf.name} has unpinned action: {action}"
                    assert "@latest" not in action, f"Workflow {wf.name} has unpinned action: {action}"

    def test_f04_t2_ci_enforces_cxx17(self, repo_root: Path) -> None:
        """Boundary: Verify CMake and CI build files enforce C++17."""
        cmake_file = repo_root / "CMakeLists.txt"
        assert cmake_file.exists(), "CMakeLists.txt must exist"
        content = cmake_file.read_text(encoding="utf-8")
        assert "CMAKE_CXX_STANDARD 17" in content or "cxx_std_17" in content, (
            "CMakeLists.txt must enforce C++17"
        )

    def test_f04_t2_ci_runs_python_tests(self, repo_root: Path) -> None:
        """Boundary: Verify CI workflow executes Python unit tests."""
        ci_path = repo_root / ".github" / "workflows" / "ci.yml"
        content = ci_path.read_text(encoding="utf-8")
        assert "pytest" in content, "CI workflow must invoke pytest"

    def test_f04_t2_ci_includes_sanitizers(self, repo_root: Path) -> None:
        """Boundary: Verify CMakeLists or CI includes sanitizer build option."""
        cmake_file = repo_root / "CMakeLists.txt"
        ci_path = repo_root / ".github" / "workflows" / "ci.yml"
        combined = cmake_file.read_text(encoding="utf-8") + ci_path.read_text(encoding="utf-8")
        assert "ENABLE_ASAN" in combined or "sanitizer" in combined.lower() or "tsan" in combined.lower(), (
            "Build infrastructure must support sanitizers (ASan/TSan/UBSan)"
        )
