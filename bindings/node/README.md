# PurpleDB for Node.js

Node.js client (CommonJS, ESM, and TypeScript definitions) for PurpleDB, the video-native embedded retrieval engine.

## Requirements

- Node.js 18 or later
- Python >= 3.9 with `purpledb==1.0.1` installed:
  ```bash
  python -m pip install "purpledb[clip]==1.0.1"
  python -m purpledb.download_models
  ```
- Note: publishing `purpledb` to the npm registry is pending; from a repository checkout you can install a local tarball via `npm pack ./bindings/node && npm install ./purpledb-*.tgz`.
- FFmpeg on `PATH` for video decoding (`addVideo`).
- Optional: set `PURPLEDB_PYTHON` to the absolute path of your Python interpreter if multiple Python environments are installed.

## Usage

### Persistent Session (Recommended for CLIP and multiple queries)

Keeps the database handle and ONNX CLIP ViT-B/32 weights loaded across calls until `close()`:

```js
import { PurpleDB } from 'purpledb';

const db = await PurpleDB.open('./videos', { embedder: 'clip' });
try {
  const videoId = await db.addVideo('./sample.mp4');
  const hits = await db.search('a train arriving', { topK: 5, videoId, startSec: 0, endSec: 60 });
  console.log(hits);
} finally {
  await db.close();
}
```

### Stateless One-Shot Calls

Opening with `new PurpleDB(path, options)` executes each method in an isolated Python subprocess and releases the directory lock immediately after each call:

```js
const { PurpleDB } = require('purpledb');

const db = new PurpleDB('./videos', { embedder: 'mock' });
const stats = await db.stats();
console.log(stats);
```

## API

- `PurpleDB.open(path, options)` — open a persistent database session
- `db.addVideo(videoPath)` — ingest video file into searchable moments
- `db.addSyntheticVideo(videoId, options)` — ingest deterministic synthetic frames for tests
- `db.addDecodedFrames(videoId, frameBuffers, width, height, channels)` — ingest raw RGB frames
- `db.search(query, topKOrOptions)` — semantic text search with optional `{ topK, videoId, startSec, endSec }`
- `db.searchByImage(imagePathOrRgb, options)` — visual similarity search by file path or RGB buffer
- `db.deleteVideo(videoId)` — cascading delete of video, moments, and vectors
- `db.vacuum()` — rebuild vector index omitting tombstones and compact LSM storage
- `db.stats()` — return `{ num_videos, num_moments, num_vectors, disk_size_bytes }`
- `db.sync()` / `db.close()` — flush to disk and close persistent session
