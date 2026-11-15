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
- Cross-platform packaging support via `cibuildwheel` targeting CPython 3.9–3.12 across Linux (`manylinux_x86_64`), macOS (`x86_64`, `arm64`), and Windows (`AMD64`).
- GitHub Actions release workflow publishing wheels and source distributions to TestPyPI.
- Formal Semantic Versioning and API Stability Policy (`docs/VERSION_POLICY.md`).

### Changed
- Relicensed PurpleDB under Apache License, Version 2.0 with copyright attributed to "PurpleDB Contributors".
- Modernized minimum supported Python version to Python 3.9 (dropped end-of-life Python 3.8 across pyproject.toml, setup.py, and documentation).
- Consolidated all public C ABI headers directly under canonical path `core/include/purpledb/`.
- Pinned CI action dependencies (`setup-ninja@v1.1.3`) for reproducible and tamper-evident builds.

### Fixed
- Eliminated all developer-specific local absolute file system paths from repository code, configuration, and documentation.
- Cleaned root repository structure by organizing architectural assets under `docs/` and removing duplicate design files.
- Added test database artifacts (`test_db*`, `test_m4_model*`) and test logs to `.gitignore` to maintain clean working trees.
