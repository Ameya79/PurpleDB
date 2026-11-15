#!/usr/bin/env python3
"""Benchmark embedding throughput for multimodal CLIP ViT-B/32."""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

# Add project bindings to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bindings" / "python"))

try:
    import psutil
except ImportError:
    psutil = None

from PIL import Image
from purpledb.embedder import OnnxClipEmbedder


def get_current_rss_mb() -> float:
    """Returns the current process RSS in MB."""
    if psutil is not None:
        return psutil.Process().memory_info().rss / (1024 * 1024)
    try:
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    except Exception:
        return 0.0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Benchmark CLIP ViT-B/32 multimodal embedding throughput."
    )
    parser.add_argument(
        "--frames",
        type=int,
        default=32,
        help="Number of synthetic image frames to embed.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=32,
        help="Batch size for image embedding.",
    )
    parser.add_argument(
        "--device",
        type=str,
        default="cpu",
        help="Device to run inference on (e.g. cpu, cuda).",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Quick execution mode with minimal frames.",
    )

    args = parser.parse_args()

    if args.frames <= 0:
        sys.stderr.write(
            f"Error: --frames must be a positive integer > 0, got {args.frames}.\n"
        )
        sys.exit(1)

    total_frames = 4 if args.quick and args.frames > 4 else args.frames
    batch_size = max(1, min(args.batch_size, total_frames))

    print(f"Initializing OnnxClipEmbedder on device='{args.device}'...")
    initial_rss = get_current_rss_mb()
    embedder = OnnxClipEmbedder()

    # Generate synthetic frames
    images = [
        Image.new("RGB", (224, 224), color=((i * 37) % 256, (i * 73) % 256, (i * 109) % 256))
        for i in range(total_frames)
    ]

    print(f"Embedding {total_frames} frames with batch_size={batch_size}...")
    start_time = time.perf_counter()
    num_embedded = 0
    for i in range(0, total_frames, batch_size):
        chunk = images[i : i + batch_size]
        _ = embedder.embed_images(chunk)
        num_embedded += len(chunk)
    elapsed = time.perf_counter() - start_time

    fps = num_embedded / elapsed if elapsed > 0 else 0.0
    peak_rss = get_current_rss_mb()

    print("\n--- Benchmark Results ---")
    print(f"Embedded:    {num_embedded} frames")
    print(f"Elapsed:     {elapsed:.3f} s")
    print(f"Throughput:  {fps:.2f} frames/sec ({fps:.2f} fps)")
    print(f"Peak RSS:    {peak_rss:.1f} MB (initial: {initial_rss:.1f} MB)")


if __name__ == "__main__":
    main()
