# Changelog

All notable changes to PurpleDB will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-11-15

### Added
- Embedded C++17 multimodal database core with LSM tree storage engine.
- WiscKey key-value separation for high-dimensional video vector embeddings stored in dedicated `.vec` segments.
- Hierarchical Navigable Small World (HNSW) proximity graph indexing with SIMD vector distance acceleration (AVX2, ARM NEON, portable scalar fallback).
- Ingest pipeline (`pdb_add_video` / `db.add_video`) featuring automatic FFmpeg frame extraction, visual scene boundary detection, and medoid thumbnail selection.
- Pure C99 Foreign Function Interface (`core/include/purpledb/purpledb_c.h`) with opaque handles, error buffers, and zero C++ exceptions crossing ABI boundaries.
- Native Python bindings via pybind11 with support for vector similarity queries, temporal range filtering, video ID scoping, and cascading deletes.
- Real multimodal ONNX Runtime embedding engine (`OnnxClipEmbedder`) supporting CLIP ViT-B/32 vision and text encoders.
- CLI model download and cache management tool (`python -m purpledb.download_models`).
- Offline deterministic `MockEmbedder` reserved exclusively for rapid, deterministic unit testing.
- Single-process directory file lock (`LOCK`) with cross-platform POSIX `fcntl` and Windows `CreateFileA` locking to guarantee catalog safety and fail fast on concurrent process access.
- Filtered search automatic fallback to SIMD brute-force scan when selective filters match fewer than $k$ graph candidates, guaranteeing 100% recall.
- Index vacuum and graph compaction (`pdb_vacuum` / `db.vacuum()`) to compact HNSW graphs and reclaim space after heavy video deletion.
- Crash-recovery fault-injection test suite and decoder fuzz testing targets for WAL logs, SSTable blocks, and vector segments.
- Reproducible benchmarking suite (`bench/benchmark_real_dataset.py`, `bench/bench_compare.py`, `bench/bench_embed.py`) and empirical documentation in `docs/BENCHMARKS.md`.
- Automated CI benchmark smoke test workflow in `.github/workflows/ci.yml`.
- Cross-platform packaging support via `cibuildwheel` targeting CPython 3.9–3.14 across Linux (`manylinux_x86_64`), macOS (`x86_64`, `arm64`), and Windows (`AMD64`).
- GitHub Actions release workflow publishing wheels and source distributions to TestPyPI, PyPI, and npm.
- Formal Semantic Versioning and API Stability Policy (`docs/VERSION_POLICY.md`).

### Changed
- Relicensed PurpleDB under Apache License, Version 2.0 with copyright attributed to "PurpleDB Contributors".
- Repositioned project documentation around the core message: "The video-native embedded retrieval engine: An embedded database for searching video by meaning."
- Reconciled all README and documentation metrics directly with empirical result files committed under `bench/results/`.
- Modernized minimum supported Python version to Python 3.9 (dropped end-of-life Python 3.8 across pyproject.toml, setup.py, and documentation).
- Consolidated all public C ABI headers directly under canonical path `core/include/purpledb/`.
- Standardized CI workflows with pre-installed Ninja and pinned GitHub Action versions (replacing `@master`).
- Added production-hardened Node.js (`purpledb` npm) client with CommonJS/ESM/TypeScript support, stdin IPC, persistent session mode, filtering, and image search.

### Fixed
- Eliminated all developer-specific local absolute file system paths from repository code, configuration, and documentation.
- Cleaned root repository structure by organizing architectural assets under `docs/` and removing duplicate design files.
- Added test database artifacts (`test_db*`, `test_m4_model*`) and test logs to `.gitignore` to maintain clean working trees.
