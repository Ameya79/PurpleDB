# PurpleDB for Node.js

Requires Node.js 18 or later and Python with `purpledb==1.0.0` installed. Install the engine with `python -m pip install purpledb==1.0.0`. Video ingestion also requires FFmpeg on PATH. Set `PURPLEDB_PYTHON` to the absolute path of your Python environment's interpreter.

```js
const { PurpleDB } = require('purpledb');

async function main() {
  const db = new PurpleDB('./videos', { embedder: 'clip' });
  await db.addVideo('./sample.mp4');
  console.log(await db.search('a train arriving', 5));
}
main().catch(console.error);
```

Each call opens and closes the database in a Python subprocess. Calls on one client run in order. Separate clients targeting the same database are subject to its single-writer lock. The default mock embedder is for testing. The clip backend requires the Python engine's model dependencies and weights. The client also exposes `stats()`, `deleteVideo(id)`, and `vacuum()`.
