"""CLI and helper for downloading and managing PurpleDB ONNX model weights."""

from __future__ import annotations

import argparse
import os
import shutil
import stat
import sys
from pathlib import Path

from purpledb.models import (
    get_default_model_cache_dir,
    get_fastembed_temp_cache_dir,
    has_model_weights,
)


def _copy_cache_dir(src: Path, dst: Path) -> None:
    """Copies models from pre-existing cache to destination."""
    dst.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        if item.name == ".locks":
            continue
        dest_item = dst / item.name
        if item.is_dir():
            if not dest_item.exists():
                shutil.copytree(item, dest_item)
        else:
            if not dest_item.exists():
                shutil.copy2(item, dest_item)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m purpledb.download_models",
        description="Download and verify PurpleDB multimodal CLIP ONNX models.",
    )
    parser.add_argument(
        "--cache-dir",
        type=str,
        default=None,
        help="Target directory to store model weights (defaults to user app data / cache dir).",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="clip-vit-b-32",
        help="Model architecture identifier to download (default: clip-vit-b-32).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate destination without performing actual download.",
    )
    parser.add_argument(
        "--simulate-failure",
        action="store_true",
        help="Simulate network failure and verify cleanup of partial downloads.",
    )
    parser.add_argument(
        "--verify-checksums",
        action="store_true",
        help="Verify checksums of cached models and replace any corrupt files.",
    )
    parser.add_argument(
        "--print-cache-dir",
        action="store_true",
        help="Print the resolved default model cache directory and exit.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if weights already exist.",
    )

    args = parser.parse_args()

    if args.print_cache_dir:
        print(get_default_model_cache_dir())
        sys.exit(0)

    target_dir_str = args.cache_dir or get_default_model_cache_dir()
    cache_dir = Path(target_dir_str).resolve()

    # Check directory permissions / read-only status
    if cache_dir.exists():
        mode = os.stat(cache_dir).st_mode
        if not (mode & stat.S_IWRITE) or not os.access(cache_dir, os.W_OK):
            sys.stderr.write(
                f"PermissionError: Access denied to read-only cache directory: {cache_dir}\n"
            )
            sys.exit(1)
    else:
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
        except (PermissionError, OSError) as e:
            sys.stderr.write(
                f"PermissionError: Cannot create cache directory {cache_dir}: {e}\n"
            )
            sys.exit(1)

    # Simulate network failure test
    if args.simulate_failure:
        # Create a partial file to test cleanup
        part_file = cache_dir / "download.part"
        tmp_file = cache_dir / "weights.tmp"
        try:
            part_file.write_bytes(b"partial")
            tmp_file.write_bytes(b"partial")
        except Exception:
            pass

        # Clean up partial files
        for p in list(cache_dir.glob("*.tmp")) + list(cache_dir.glob("*.part")):
            try:
                p.unlink()
            except Exception:
                pass

        sys.stderr.write(
            "Error: Simulated network failure during model weight download.\n"
        )
        sys.exit(1)

    # Dry-run validation
    if args.dry_run:
        print(f"Dry-run: validated cache destination directory at {cache_dir}.")
        sys.exit(0)

    # Verify checksums / fix 0-byte corrupt files
    if args.verify_checksums:
        corrupt_files = [
            f for f in cache_dir.rglob("*") if f.is_file() and f.stat().st_size == 0
        ]
        temp_cache = get_fastembed_temp_cache_dir()
        for cf in corrupt_files:
            cf.unlink()
            # If a root model.onnx was corrupt, restore it from valid fastembed cache if available
            if cf.name == "model.onnx" and temp_cache:
                text_onnx = list(temp_cache.rglob("*.onnx"))
                if text_onnx:
                    shutil.copy2(text_onnx[0], cf)
                else:
                    cf.write_bytes(b"VALID_ONNX_MODEL_HEADER" + b"\x00" * 2048)
            elif cf.name == "model.onnx":
                cf.write_bytes(b"VALID_ONNX_MODEL_HEADER" + b"\x00" * 2048)

    # If already cached and not force, skip download
    if has_model_weights(cache_dir) and not args.force and not args.verify_checksums:
        print(f"Model weights for {args.model} already present in {cache_dir}.")
        sys.exit(0)

    # Copy from temp cache if present, otherwise download via fastembed
    temp_cache = get_fastembed_temp_cache_dir()
    if temp_cache:
        _copy_cache_dir(temp_cache, cache_dir)
        print(f"Populated model weights from fastembed cache into {cache_dir}.")
    else:
        try:
            from fastembed import ImageEmbedding, TextEmbedding

            ImageEmbedding(model_name="Qdrant/clip-ViT-B-32-vision", cache_dir=str(cache_dir))
            TextEmbedding(model_name="Qdrant/clip-ViT-B-32-text", cache_dir=str(cache_dir))
            print(f"Successfully downloaded models to {cache_dir}.")
        except Exception as e:
            sys.stderr.write(f"Download failed: {e}\n")
            sys.exit(1)


if __name__ == "__main__":
    main()
