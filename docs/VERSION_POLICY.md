# PurpleDB Versioning and Stability Policy

PurpleDB follows [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html) (`MAJOR.MINOR.PATCH`) to communicate stability, compatibility, and deprecation schedules across the C++ engine, public C ABI, Python bindings, and on-disk file formats.

---

## 1. Version Numbering Scheme

Given a version number `MAJOR.MINOR.PATCH`:

- **MAJOR**: Incompatible API, ABI, or on-disk storage format changes that require code alterations or database format migration.
- **MINOR**: Backward-compatible new features, new C ABI exports, performance improvements, or new query capabilities.
- **PATCH**: Backward-compatible bug fixes, security patches, documentation clarifications, and test infrastructure updates.

Pre-release versions are denoted with suffixes such as `-alpha.N`, `-beta.N`, or `-rc.N` (e.g., `1.1.0-rc.1`).

---

## 2. Interface Stability Guarantees

PurpleDB exposes three distinct interfaces, each governed by specific stability guarantees:

### 2.1 Stable C Foreign Function Interface (`core/include/purpledb/purpledb_c.h`)

The C99 ABI is the **primary stable interface** for PurpleDB and the foundation for all language bindings (Python, Rust, Go, Node.js):

- **Opaque Handles**: Internal structs (`pdb_t`, `pdb_options_t`, `pdb_query_t`, `pdb_result_t`) are opaque pointers. Internal memory layouts are never exposed directly to callers.
- **Error Handling**: Functions return error codes or use `pdb_last_error(pdb_t*)`. No C++ exceptions cross the C ABI boundary.
- **ABI Invariance**: Existing function signatures and return types are strictly preserved across MINOR and PATCH releases within a MAJOR version.
- **Additions**: New functions may be added in MINOR versions without altering or invalidating existing symbols.
- **Struct Versioning**: Publicly extensible structs (such as configuration options) begin with a `uint32_t struct_size` field to preserve forward and backward compatibility when new fields are appended.

### 2.2 Python Client API (`purpledb`)

The Python package provides high-level idioms over the core engine:

- **Public Surface**: Documented classes (`purpledb.Database`, `purpledb.Moment`, `purpledb.SearchResult`) and top-level helpers are covered by backward compatibility guarantees.
- **Deprecation Cycle**:
  1. A feature marked for deprecation will raise a standard `DeprecationWarning` for at least one MINOR release prior to removal.
  2. Deprecations are explicitly noted in `CHANGELOG.md` with recommended migration alternatives.
  3. Deprecated methods are removed only upon a MAJOR version boundary.
- **Runtime Support**: Follows official CPython lifecycles. When a Python version reaches official End-of-Life (EOL), support will be dropped in the subsequent MINOR release. PurpleDB currently targets CPython 3.9 through 3.14.

### 2.3 Internal C++ Core (`purpledb::*`)

The internal C++ headers under `core/storage/`, `core/vector/`, and `core/pipeline/` are considered internal implementation details. Applications seeking long-term ABI stability must interface via `purpledb_c.h` or the official Python bindings.

---

## 3. On-Disk Format Compatibility

PurpleDB persists data across LSM SSTables, WAL log records, `.vec` vector segments, and HNSW proximity graph snapshots:

- **Format Headers**: Every persisted file format starts with a 32-bit magic number and a 32-bit format version number.
- **Backward Compatibility**: Within a MAJOR version, newer PurpleDB binaries can read databases created by earlier MINOR/PATCH versions of the same MAJOR series.
- **Compaction Upgrades**: Minor format improvements are converted in-place during standard LSM compaction or explicit index vacuum operations without user intervention.
- **Breaking Format Changes**: Any format alteration requiring external migration tools or precluding backward compatibility will trigger a MAJOR version bump.

---

## 4. Release Cadence

- **Patch Releases**: Issued as needed for bug and security fixes.
- **Minor Releases**: Scheduled approximately quarterly, introducing non-breaking features and performance optimizations.
- **Major Releases**: Reserved for substantial architectural transitions or breaking ABI/storage revisions, accompanied by migration guides and transition windows.


## Registry releases

Pull requests build and test wheels and a source archive. A release tag such as `v1.0.0` must match both package manifests. The tag workflow tests the engine, uploads to TestPyPI, publishes the same distributions to PyPI, and tests the packed npm client against a release wheel before publishing it.

Configure trusted publishers for repository `Ameya79/PurpleDB`, workflow `release.yml`, and the matching GitHub environments `testpypi`, `pypi`, and `npm`. Configure required reviewers in the production environments if releases require manual approval. For a new npm package, establish package ownership and its trusted publisher before relying on automated publishing. Registry versions are immutable.
