const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

let pkgJsonPath;
try {
  pkgJsonPath = require.resolve('purpledb/package.json');
} catch (err) {
  if (err && err.code === 'MODULE_NOT_FOUND') {
    pkgJsonPath = path.resolve(__dirname, '..', '..', 'bindings', 'node', 'package.json');
  } else {
    throw err;
  }
}
const pkgDir = path.dirname(pkgJsonPath);
const { PurpleDB } = require(pkgDir);

test('packed client ingests, searches, deletes and survives a failed request', async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'purpledb-node-'));
  try {
    const db = new PurpleDB(path.join(root, 'db'));
    const video = path.join(root, 'test clip.synth');
    await fs.writeFile(video, 'fixture');
    await assert.rejects(db.addVideo(path.join(root, 'missing.mp4')));
    const [id, stats] = await Promise.all([db.addVideo(video), db.stats()]);
    assert.equal(stats.num_videos, 1);
    assert.equal((await db.search('test', 1))[0].video_id, id);
    await db.deleteVideo(id);
    await db.vacuum();
    assert.deepEqual(await db.search('test'), []);
  } finally {
    await fs.rm(root, { recursive: true, force: true });
  }
});

test('persistent session, filters, image search, special queries and ESM import work cleanly', async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'purpledb-node-persist-'));
  try {
    const esm = await import(pathToFileURL(path.join(pkgDir, 'index.mjs')).href);
    assert.equal(typeof esm.PurpleDB, 'function');

    const dbPath = path.join(root, 'db');
    const db = await esm.PurpleDB.open(dbPath, { dim: 32, persistent: true });
    try {
      await db.addSyntheticVideo('vid_alpha', { count: 4, fps: 1.0, width: 16, height: 16 });
      const rgbFrame = Buffer.alloc(16 * 16 * 3, 42);
      await db.addDecodedFrames('vid_beta', [[rgbFrame, 0.0], [rgbFrame, 1.0]], 16, 16, 3);

      const second = new PurpleDB(dbPath, { dim: 32 });
      await assert.rejects(second.stats(), /locked/i);

      const specialQuery = 'quote "test" \\ newline\n' + 'x'.repeat(2048);
      const filteredHits = await db.search(specialQuery, {
        topK: 5,
        videoId: 'vid_beta',
        startSec: 0.0,
        endSec: 5.0,
      });
      assert.ok(filteredHits.length > 0);
      assert.ok(filteredHits.every((h) => h.video_id === 'vid_beta'));

      const imgHits = await db.searchByImage(rgbFrame, { width: 16, height: 16, channels: 3, topK: 2 });
      assert.ok(imgHits.length > 0);
      await db.sync();
    } finally {
      await db.close();
      await db.close();
    }

    assert.equal(db.isClosed, true);
    const reopened = new PurpleDB(dbPath, { dim: 32 });
    const stats = await reopened.stats();
    assert.equal(stats.num_videos, 2);

    const bounded = await PurpleDB.open(dbPath, { dim: 32, maxBuffer: 64 });
    try {
      await assert.rejects(bounded.search('bounded', { topK: 5 }), /maxBuffer/i);
    } finally {
      await bounded.close();
    }
  } finally {
    await fs.rm(root, { recursive: true, force: true });
  }
});
