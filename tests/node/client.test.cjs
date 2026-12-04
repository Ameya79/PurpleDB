const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { PurpleDB } = require('purpledb');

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
