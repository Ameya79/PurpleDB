<p align="center">
  <img src="assets/logo.png" alt="PurpleDB Logo" width="160" />
</p>

<h1 align="center">PurpleDB</h1>

<p align="center">
  <b>The video-native embedded retrieval engine.</b>
</p>

<p align="center">
  <i>An embedded database for searching video by meaning.</i>
</p>

<p align="center">
  <a href="https://github.com/Ameya79/PurpleDB/actions"><img src="https://img.shields.io/github/actions/workflow/status/Ameya79/PurpleDB/ci.yml?branch=main&label=CI&logo=github" alt="CI Status" /></a>
  <a href="https://pypi.org/project/purpledb/"><img src="https://img.shields.io/badge/python-3.9%20%7C%203.10%20%7C%203.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-blue.svg?logo=python" alt="Python Versions" /></a>
  <a href="https://en.wikipedia.org/wiki/C%2B%2B17"><img src="https://img.shields.io/badge/standard-C%2B%2B17-blue.svg?logo=c%2B%2B" alt="C++17" /></a>
  <a href="#benchmarks"><img src="https://img.shields.io/badge/point%20get-336K%20ops%2Fsec-success.svg" alt="Throughput" /></a>
  <a href="#benchmarks"><img src="https://img.shields.io/badge/HNSW%20search-6.8%20ms-success.svg" alt="Latency" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue.svg" alt="License" /></a>
</p>

---

## Overview

**PurpleDB** is an embedded, single-binary multimodal retrieval engine written in C++17 with native Python bindings. Purpose-built for local video collections, autonomous systems, edge media processing, and desktop applications, PurpleDB is the **video-native embedded retrieval engine** that transforms video files into searchable moments in a single call.

Unlike general-purpose vector indexes that require you to stitch together FFmpeg child processes, frame-sampling scripts, external metadata databases, and network vector servers, PurpleDB integrates video understanding directly into the storage and indexing layer.

### Video-Native Engine Capabilities
- **File to Searchable Moments in One Call**: Simply call `db.add_video("clip.mp4")`. The engine automatically decodes video frames, detects visual scene cuts, clusters consecutive frames into coherent temporal moments, selects representative medoid thumbnails, and computes CLIP embeddings.
- **Scene & Moment Grouping with Timestamps**: Video moments preserve precise temporal boundaries (`start_sec`, `end_sec`). Queries return exact timestamps rather than arbitrary frame indices.
- **Cascading $O(1)$ Deletions**: Deleting a video via `db.delete_video(video_id)` atomically cascades across all associated moments, vector segments, graph nodes, and LSM metadata records using bitset tombstones. Reclaim index space anytime with `db.vacuum()`.
- **Temporal & Video-Scoped Filters**: Filter searches by video ID or time window (`start_sec`, `end_sec`). When selective filters yield fewer than $k$ candidates from the approximate graph, the engine automatically falls back to an exact SIMD scan.
- **Embedded & Zero-Config**: Runs directly inside your application process with zero external daemon processes, zero configuration files, and zero network overhead—just like SQLite or DuckDB. Single-process concurrency is safely guarded by an operating system file lock (`LOCK`).
- **Content-Addressed Deduplication**: Ingested files are fingerprinted with streaming SHA-256 to prevent duplicate storage and redundant embedding computation.

---

## When to Use PurpleDB (Positioning & Comparisons)

PurpleDB is positioned specifically as a **video-native embedded retrieval engine**. It is **not** a general-purpose columnar replacement for LanceDB, FAISS, or Chroma. Choosing the right tool depends on your data modality and architectural boundaries:

- **Use PurpleDB when**: You are searching video by meaning on local devices, embedded systems, desktop apps, or single-node media services. You need automatic scene cut detection, temporal moment boundaries, embedded ACID storage, and single-call video ingestion without external infrastructure.
- **Use LanceDB when**: You are managing large-scale tabular or columnar multimodal datasets, require complex multi-attribute SQL analytics, need seamless Apache Arrow integration, or store terabytes of data directly in cloud object stores (AWS S3, Google Cloud Storage).
- **Use FAISS when**: You need maximum raw in-memory vector math throughput or GPU CUDA matrix acceleration for billions of vectors, and your application already manages its own storage, metadata, and video processing.
- **Use Chroma when**: You are building traditional document retrieval-augmented generation (RAG) pipelines for text chunks and markdown documents in client-server Python environments.

### Competitive Positioning Matrix

All comparative claims and performance numbers below are verified against empirical measurements in [`bench/results/comparison_benchmark.txt`](bench/results/comparison_benchmark.txt) and documented in [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md):

| Engine | Architecture | Video Ingestion | Temporal Filtering | Storage & Indexing | Ingest Throughput (1k) | Search Latency (p50) | License |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PurpleDB** | Embedded in-process C++17 library | Native (automatic FFmpeg decoding, scene cuts, moments) [^1] | Native (start_sec to end_sec intervals) [^1] | WiscKey LSM + .vec segment log + HNSW [^1] | **92.8 vectors/sec** [^2] | **0.41 ms** [^2] | **Apache-2.0** |
| **LanceDB** | Embedded columnar engine | Manual (requires external video pipelines) | SQL filter expressions on table columns | Lance columnar format (NVMe / cloud S3) | **5,114.2 vectors/sec** [^2] | **19.29 ms** [^2] | **Apache-2.0** |
| **FAISS** | Embedded in-memory vector library | None (pure vector matrix input) | None (must filter externally) | Pure volatile RAM (manual serialization) | **6,401.5 vectors/sec** [^2] | **0.18 ms** [^2] | **MIT** |
| **Chroma** | Embedded or client-server architecture | None (text / vector embeddings only) | Metadata dictionary filtering | SQLite / DuckDB / persistent files | Varies by backing store | ~2–10 ms | **Apache-2.0** |

[^1]: Verified via PurpleDB architectural test suite (`purpledb_tests.exe`) and Python acceptance suite (`pytest tests/python`).
[^2]: Empirically measured under identical test parameters (1,000 vectors, 512-dim CLIP geometry, 30 queries) using [`bench/bench_compare.py`](bench/bench_compare.py). Raw results committed under [`bench/results/comparison_benchmark.txt`](bench/results/comparison_benchmark.txt). Detailed analysis in [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md).

---

## Target Applications & Use Cases

- **Desktop Media & Video Editing**: In-app semantic moment search for personal video archives, video editors, and digital asset managers.
- **Autonomous Robotics & Drones**: Local, offline video event indexing on embedded edge devices (NVIDIA Jetson, Raspberry Pi) without cloud connectivity.
- **Video-RAG (Retrieval-Augmented Generation)**: Ground multimodal AI agents and vision-language models with exact temporal video citations.
- **Security & Smart Surveillance**: Local, privacy-preserving semantic search across surveillance footage without transmitting video feeds to third-party APIs.

### Explicit Non-Goals
- **Not a Distributed Cloud Database**: PurpleDB is designed for single-node, embedded workloads. It does not provide distributed consensus (Raft/Paxos), multi-master replication, or distributed query execution.
- **Not a General OLAP Data Warehouse**: PurpleDB does not replace columnar engines for arbitrary multi-table relational joins or petabyte-scale data lakes.

---

## Quickstart (Python)

### Installation

**Python (PyPI or repository source)**:
```bash
# Install from PyPI with ONNX CLIP support
python -m pip install "purpledb[clip]"

# Or install directly from source
python -m pip install ".[clip]"

# Download and verify CLIP ViT-B/32 ONNX weights
python -m purpledb.download_models
python -m purpledb.download_models --verify-checksums
```
> Note: Video container ingestion (`db.add_video("...")`) requires `ffmpeg` installed on `PATH`; ingesting pre-decoded frames (`db.add_decoded_frames(...)`) requires no external binary.

**Node.js (npm)**:
```bash
# Package source is in bindings/node/ (npm registry publication pending; pack locally via `npm pack ./bindings/node`)
npm install purpledb
```
Requires Python >= 3.9 with `purpledb==1.0.1` installed (and FFmpeg on `PATH` for video ingestion). See the [Node.js client guide](bindings/node/README.md).

### Basic Usage

```python
import purpledb

# Open or create an embedded database directory
# Use embedder="clip" for real ONNX CLIP ViT-B/32, or "mock" for offline deterministic testing
with purpledb.open("./my_videos", embedder="clip") as db:
    # 1. Ingest a video file (extracts frames, clusters scenes, indexes moments)
    video_id = db.add_video("vacation.mp4")
    print(f"Ingested video ID: {video_id}")

    # 2. Natural language text search for specific moments
    hits = db.search("dog catching a frisbee on the beach", top_k=5)
    for hit in hits:
        print(f"[{hit.start_sec:.1f}s - {hit.end_sec:.1f}s] Video: {hit.video_id} (score: {hit.score:.3f})")

    # 3. Visual search by example image
    image_hits = db.search_by_image("frisbee_sample.jpg", top_k=3)

    # 4. Filtered search scoped to specific videos or time ranges
    # Falls back to exact SIMD scan if selective filters match fewer than k candidates
    scoped_hits = db.search(
        "golden sunset",
        top_k=5,
        filter={"video_id": video_id, "start_sec": 10.0, "end_sec": 45.0}
    )

    # 5. Inspect database statistics
    print(db.stats())

    # 6. Rebuild graph and reclaim disk space after heavy deletes
    db.delete_video(video_id)
    db.vacuum()
```

---

## Quickstart (C / C++ Native ABI)

PurpleDB exports a stable pure C99 foreign function interface ([`core/include/purpledb/purpledb_c.h`](core/include/purpledb/purpledb_c.h)) with opaque handles and zero exceptions crossing the ABI boundary. The C ABI currently bundles the built-in `"mock"` / `"local"` deterministic embedder (`dim=32`) for C integration and testing; real ONNX CLIP embeddings run through the Python package (`purpledb.open(..., embedder="clip")`).

```c
#include <purpledb/purpledb_c.h>
#include <stdio.h>

int main(void) {
    pdb_t* db = NULL;
    if (pdb_open("./my_videos", "mock", &db) != PDB_OK) {
        fprintf(stderr, "Failed to open database: %s\n", pdb_last_error());
        return 1;
    }

    // Ingest a video
    char video_id[128];
    pdb_add_video(db, "vacation.mp4", video_id, sizeof(video_id));

    // Execute semantic search
    pdb_results_t* results = NULL;
    pdb_search_text(db, "sunset over ocean", 5, NULL, &results);

    int count = pdb_results_count(results);
    for (int i = 0; i < count; ++i) {
        const char* vid = NULL;
        uint32_t moment_id = 0;
        double start_sec = 0.0, end_sec = 0.0;
        float score = 0.0f;
        pdb_results_get(results, i, &vid, &moment_id, &start_sec, &end_sec, &score, NULL, NULL);
        printf("Hit %d: %s [%.1fs - %.1fs] score=%.3f\n", i, vid, start_sec, end_sec, score);
    }

    // Free resources
    pdb_results_destroy(results);
    pdb_close(db);
    return 0;
}
```

---

## Benchmarks

All benchmark figures reported below are generated by scripts committed to this repository and measured on a developer workstation (AMD Ryzen / Intel x86_64 CPU, 16 GB RAM, Windows 11 / Linux):

### 1. Storage Engine Throughput (Key-Value Core)
*Measured with `bench/db_bench.cc` on 20,000 keys (100-byte values, 4 MiB write buffer, 4 KiB blocks, 10 bits/key Bloom filter). Raw results in [`bench/results/m4_benchmark.txt`](bench/results/m4_benchmark.txt):*

| Operation | Throughput | Bandwidth | Notes |
| :--- | :--- | :--- | :--- |
| **Point Get (`readrandom`)** | **336,414 ops/sec** | **37.22 MB/sec** | 100% cache hits via SkipList & 16-way sharded block cache |
| **Bloom Negative Lookup (`readmissing`)** | **328,295 ops/sec** | **36.32 MB/sec** | 100% negative rejection with zero disk block reads |
| **Sequential Put (`fillseq`)** | **81,821 ops/sec** | **9.05 MB/sec** | MemTable append + 32 KiB block-framed WAL |
| **Random Put (`fillrandom`)** | **47,066 ops/sec** | **5.21 MB/sec** | Sustained writes under background leveled compaction |

### 2. High-Dimensional Vector Search & Indexing (512-Dimensional Geometry)
*Measured with `bench/vec_bench.cc` evaluating **5,000 vectors** for graph indexing and 10,000 vectors for raw segment append. Raw results in [`bench/results/m6_benchmark.txt`](bench/results/m6_benchmark.txt) and [`bench/results/m5_benchmark.txt`](bench/results/m5_benchmark.txt):*

| Operation | Evaluated Size | Measured Performance | Latency | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Raw Vector Append** | 10,000 vectors | **2,998.4 vectors/sec** | 0.33 ms/vec | Append-only `.vec` segment writes without graph index |
| **Vector Ingest + HNSW Build** | 5,000 vectors | **89.3 vectors/sec** | 11.2 ms/vec | Full HNSW graph construction ($M=16, efC=200$) |
| **HNSW Top-10 Search** | 5,000 vectors | **146.60 QPS** | **6.82 ms/query** | Approximate proximity graph search ($efSearch=64$) |
| **SIMD Exact Cosine Scan** | 5,000 vectors | **22.36 QPS** | 44.72 ms/query | AVX2 / NEON SIMD linear scan baseline |
| **Vector Segment Scan (CRC)** | 5,000 vectors | **13,762.9 vectors/sec** | 26.9 MB/sec | Hardware Castagnoli CRC-32C segment verification |
| **HNSW Snapshot Cold Open** | 5,000 vectors | **Instant open (1.017 s)** | — | Zero graph re-indexing on cold database restart |

### 3. Automated Benchmark Smoke Test in CI
The GitHub Actions workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml) executes an automated benchmark smoke test on every pull request to continuously verify ingest throughput and latency bounds without regression. Detailed benchmark methodology and reproducing instructions are documented in [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md).

---

## Status and limitations

### Project Maturity
PurpleDB is currently in **Beta (Active Development)**. The core C++ storage engine, WiscKey vector segments, HNSW index, C ABI, and Python bindings are fully functional and pass the complete test suite. APIs follow [Semantic Versioning](docs/VERSION_POLICY.md).

### Operational Constraints & Memory Scaling
- **Single-Writer Directory Lock**: An exclusive OS-level file lock (`LOCK`) protects each database directory. If multiple processes attempt to open the same directory concurrently, secondary processes fail fast with an immediate `RuntimeError` / `IOError` ("Database directory is locked by another process"), preventing catalog corruption.
- **HNSW Memory Requirements**: The HNSW proximity graph resides in physical RAM and requires approximately **1.2 KB of RAM per indexed vector**. Real memory scaling:
  - **10,000 vectors (10k)**: $\approx 12\text{ MB}$ RAM
  - **100,000 vectors (100k)**: $\approx 120\text{ MB}$ RAM
  - **1,000,000 vectors (1M)**: $\approx 1.2\text{ GB}$ RAM (requires 64-bit OS & $\ge 2\text{ GB}$ system RAM)
  - **10,000,000 vectors (10M)**: $\approx 12\text{ GB}$ RAM (requires $\ge 16\text{ GB}$ system RAM)
- **Filtered Search Fallback**: Approximate nearest neighbor search on selective filters can miss valid candidates if the graph traversal does not reach them. When active filters return fewer than $k$ matches, PurpleDB automatically falls back to an exact SIMD scan across valid candidates.
- **FFmpeg External Dependency**: Ingesting video container files (`db.add_video`) delegates frame decoding to an isolated FFmpeg subprocess. FFmpeg must be present in `PATH`. Synthetic frame ingestion (`db.add_decoded_frames`) requires no external dependencies.

For comprehensive architectural boundaries and concurrency rules, see [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md).

---

## Building from Source

### Prerequisites
- **C++ Compiler**: GCC $\ge 11$, Clang $\ge 14$, or MSVC $\ge 2019$ (C++17 compliant)
- **CMake**: Version $\ge 3.16$
- **Ninja**: Recommended for fast multi-threaded builds

### Compilation & Test Suite
```bash
# Clone repository
git clone https://github.com/Ameya79/PurpleDB.git
cd PurpleDB

# Configure release build
cmake -B build -G "Ninja" -DCMAKE_BUILD_TYPE=Release

# Build database library, benchmark runners, and test suite
cmake --build build --config Release

# Run C++ unit and acceptance test suite
./build/purpledb_tests

# Run Python integration test suite
pytest tests/python -v

# Run Node.js client tests
node --test tests/node/client.test.cjs
```

---

## Web Framework Integrations

PurpleDB releases the Python Global Interpreter Lock (GIL) during all computationally intensive C++ operations, allowing concurrent async queries and background video ingestion:

- **FastAPI**: Ingest videos via background worker tasks and serve sub-10ms search endpoints ([`examples/fastapi_app.py`](examples/fastapi_app.py)).
- **Flask**: Microservices and lightweight REST endpoints ([`examples/flask_app.py`](examples/flask_app.py)).
- **Django**: Integration with Django views and Celery tasks ([`examples/django_example.py`](examples/django_example.py)).

---

## License

PurpleDB is open-source software licensed under the [Apache-2.0 License](LICENSE).
Copyright (c) 2026 PurpleDB Contributors.
