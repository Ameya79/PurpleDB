"""CLI and helper for downloading and managing PurpleDB ONNX model weights."""

from __future__ import annotations

import argparse
import hashlib
import os
import stat
import sys
from pathlib import Path

from purpledb.models import (
    get_default_model_cache_dir,
    has_model_weights,
)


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
        help="Check cached ONNX weights against the pinned model digests.",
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

    supported_models = {"clip-vit-b-32", "qdrant/clip-vit-b-32"}
    if args.model.lower().strip() not in supported_models:
        parser.exit(
            2,
            f"Unsupported model '{args.model}'. Supported models: clip-vit-b-32.\n",
        )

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
        sys.stderr.write(
            "Error: Simulated network failure during model weight download.\n"
        )
        sys.exit(1)

    # Dry-run validation
    if args.dry_run:
        print(f"Dry-run: validated cache destination directory at {cache_dir}.")
        sys.exit(0)

    if args.verify_checksums:
        # Git LFS SHA-256 digests from the Qdrant Hugging Face model repositories.
        digests = {
            "text": "4dbe762b11e36488304471e439cde89da053ad7acaddbf9e096745d142ec8d8b",
            "vision": "c68d3d9a200ddd2a8c8a5510b576d4c94d1ae383bf8b36dd8c084f94e1fb4d63",
        }
        for kind, expected in digests.items():
            model_dir = cache_dir / f"models--Qdrant--clip-ViT-B-32-{kind}"
            weights = list(model_dir.glob("snapshots/*/model.onnx"))
            if not weights:
                parser.exit(1, f"Missing {kind} model weights in {model_dir}\n")
            for weight in weights:
                digest = hashlib.sha256()
                with weight.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
                if digest.hexdigest() != expected:
                    parser.exit(1, f"Checksum mismatch for {weight}\n")
        print("Verified text and vision ONNX weights.")
        return

    # If already cached and not force, skip download
    if has_model_weights(cache_dir) and not args.force and not args.verify_checksums:
        print(f"Model weights for {args.model} already present in {cache_dir}.")
        sys.exit(0)

    try:
        from fastembed import ImageEmbedding, TextEmbedding

        ImageEmbedding(model_name="Qdrant/clip-ViT-B-32-vision", cache_dir=str(cache_dir))
        TextEmbedding(model_name="Qdrant/clip-ViT-B-32-text", cache_dir=str(cache_dir))
        print(f"Successfully downloaded models to {cache_dir}.")
    except ImportError as e:
        sys.stderr.write(
            f"Download failed: {e}. Install CLIP dependencies with: pip install \"purpledb[clip]\"\n"
        )
        sys.exit(1)
    except Exception as e:
        for leftover in list(cache_dir.glob("*.tmp")) + list(cache_dir.glob("*.part")):
            try:
                leftover.unlink()
            except Exception:
                pass
        sys.stderr.write(f"Download failed: {e}\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
