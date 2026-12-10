"""Tier 2 Contracts: Feature 8 (Model Download CLI & Cache Management)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest


@pytest.mark.tier2
@pytest.mark.m2
class TestFeature08ModelDownloadCLI:
    """Feature 8: python -m purpledb.download_models CLI and model cache management."""

    @pytest.mark.xfail(reason="Milestone M2 pending: download_models CLI module", strict=False)
    def test_f08_t1_cli_download_models_help(self, run_isolated_python) -> None:
        """Verify python -m purpledb.download_models --help exits 0 and prints options."""
        res = run_isolated_python(["-m", "purpledb.download_models", "--help"])
        assert res.returncode == 0, f"CLI help failed: {res.stderr}"
        assert "--cache-dir" in res.stdout
        assert "--model" in res.stdout or "--force" in res.stdout

    @pytest.mark.xfail(reason="Milestone M2 pending: --cache-dir flag support", strict=False)
    def test_f08_t1_cli_download_models_cache_flag(self, tmp_path: Path, run_isolated_python) -> None:
        """Verify CLI accepts --cache-dir flag and validates destination."""
        custom_cache = tmp_path / "custom_models"
        res = run_isolated_python(
            ["-m", "purpledb.download_models", "--cache-dir", str(custom_cache), "--dry-run"]
        )
        assert res.returncode == 0

    @pytest.mark.xfail(reason="Milestone M2 pending: missing weights informative error", strict=False)
    def test_f08_t1_missing_weights_informative_error(self, tmp_path: Path) -> None:
        """Verify missing weights raise error prompting python -m purpledb.download_models."""
        import purpledb
        empty_cache = tmp_path / "empty_cache"
        empty_cache.mkdir()

        with pytest.raises((FileNotFoundError, RuntimeError)) as exc_info:
            purpledb.open(tmp_path / "test_db", embedder="onnx", model_dir=str(empty_cache))

        err_msg = str(exc_info.value)
        assert "python -m purpledb.download_models" in err_msg, (
            f"Error message must instruct user to run download command, got: '{err_msg}'"
        )

    def test_f08_t1_no_committed_weights_in_git(self, repo_root: Path) -> None:
        """Verify no large *.onnx or *.bin model files are tracked in git repository."""
        weight_exts = {".onnx", ".bin", ".pt", ".pth", ".safetensors"}
        committed_weights = []
        for p in repo_root.rglob("*"):
            if p.is_file() and p.suffix.lower() in weight_exts and ".git" not in p.parts:
                size_mb = p.stat().st_size / (1024 * 1024)
                if size_mb > 1.0:
                    committed_weights.append((p.relative_to(repo_root), f"{size_mb:.1f} MB"))
        assert not committed_weights, f"Committed model weights found in repo: {committed_weights}"

    @pytest.mark.xfail(reason="Milestone M2 pending: user app data cache resolution", strict=False)
    def test_f08_t1_default_cache_in_user_data(self) -> None:
        """Verify default cache path is located in standard user cache/appdata directory."""
        from purpledb.models import get_default_model_cache_dir
        cache_dir = Path(get_default_model_cache_dir())
        str_path = str(cache_dir).lower()
        assert "purpledb" in str_path
        if os.name == "nt":
            assert "appdata" in str_path or "local" in str_path or "cache" in str_path
        else:
            assert ".cache" in str_path

    @pytest.mark.xfail(reason="Milestone M2 pending: download network failure cleanup", strict=False)
    def test_f08_t2_download_network_error_cleanup(self, tmp_path: Path, run_isolated_python) -> None:
        """Boundary: Interrupted or aborted download leaves no corrupt partial files."""
        res = run_isolated_python(
            ["-m", "purpledb.download_models", "--cache-dir", str(tmp_path), "--simulate-failure"]
        )
        assert res.returncode != 0, "Execution with --simulate-failure must exit with error code"
        stderr_lower = res.stderr.lower()
        assert "no module named" not in stderr_lower, (
            f"purpledb.download_models module not implemented yet: {res.stderr}"
        )
        assert any(k in stderr_lower for k in ["download", "network", "simulat", "failed", "error"]), (
            f"Expected download error message in stderr, got: {res.stderr}"
        )
        leftover_partials = list(tmp_path.glob("*.tmp")) + list(tmp_path.glob("*.part"))
        assert not leftover_partials, f"Partial files left after failed download: {leftover_partials}"

    @pytest.mark.xfail(reason="Milestone M2 pending: download idempotency", strict=False)
    def test_f08_t2_download_idempotency(self, tmp_path: Path, run_isolated_python) -> None:
        """Boundary: Running download CLI twice on valid cache skips re-download."""
        # Dry-run validation
        res1 = run_isolated_python(["-m", "purpledb.download_models", "--cache-dir", str(tmp_path)])
        res2 = run_isolated_python(["-m", "purpledb.download_models", "--cache-dir", str(tmp_path)])
        assert res1.returncode == 0
        assert res2.returncode == 0

    @pytest.mark.xfail(reason="Milestone M2 pending: corrupted cached model checksum", strict=False)
    def test_f08_t2_corrupted_cached_model_redownload(self, tmp_path: Path, run_isolated_python) -> None:
        """Boundary: 0-byte corrupt model file is detected and replaced."""
        corrupt_file = tmp_path / "model.onnx"
        corrupt_file.write_bytes(b"")
        res = run_isolated_python(
            ["-m", "purpledb.download_models", "--cache-dir", str(tmp_path), "--verify-checksums"]
        )
        assert res.returncode == 0

    @pytest.mark.xfail(reason="Milestone M2 pending: read-only cache dir rejection", strict=False)
    def test_f08_t2_readonly_cache_dir_rejection(self, tmp_path: Path, run_isolated_python) -> None:
        """Boundary: Read-only cache dir raises informative error."""
        ro_dir = tmp_path / "readonly_cache"
        ro_dir.mkdir()
        # Mark read-only
        os.chmod(ro_dir, 0o444)
        try:
            res = run_isolated_python(["-m", "purpledb.download_models", "--cache-dir", str(ro_dir)])
            assert res.returncode != 0, "Opening in read-only directory must fail"
            stderr_lower = res.stderr.lower()
            assert "no module named" not in stderr_lower, (
                f"purpledb.download_models not implemented yet: {res.stderr}"
            )
            assert any(k in stderr_lower for k in ["permission", "read-only", "access denied", "errno 13", "error"]), (
                f"Expected permission error in stderr, got: {res.stderr}"
            )
        finally:
            os.chmod(ro_dir, 0o777)

    @pytest.mark.xfail(reason="Milestone M2 pending: PURPLEDB_MODEL_DIR environment override", strict=False)
    def test_f08_t2_env_var_cache_override(self, tmp_path: Path, run_isolated_python) -> None:
        """Boundary: Setting PURPLEDB_MODEL_DIR overrides default cache location."""
        custom_env = tmp_path / "env_cache"
        res = run_isolated_python(
            ["-m", "purpledb.download_models", "--print-cache-dir"],
            env_extra={"PURPLEDB_MODEL_DIR": str(custom_env)},
        )
        assert res.returncode == 0
        assert str(custom_env) in res.stdout
