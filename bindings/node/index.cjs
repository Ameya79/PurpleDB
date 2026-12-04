'use strict';

const { execFile } = require('node:child_process');
const { join, resolve } = require('node:path');
const { promisify } = require('node:util');

const execute = promisify(execFile);
const worker = join(__dirname, 'worker.py');

class PurpleDB {
  #pending = Promise.resolve();
  #path;
  #python;
  #embedder;

  constructor(path, { python = process.env.PURPLEDB_PYTHON || (process.platform === 'win32' ? 'python' : 'python3'), embedder = 'mock' } = {}) {
    this.#path = resolve(path);
    this.#python = python;
    this.#embedder = embedder;
  }

  #run(operation, ...args) {
    const next = this.#pending.then(async () => {
      const result = await execute(this.#python, [
        '-I', worker, this.#path, this.#embedder, operation, JSON.stringify(args)
      ], { windowsHide: true, maxBuffer: 16 * 1024 * 1024 });
      return JSON.parse(result.stdout);
    });
    this.#pending = next.catch(() => {});
    return next;
  }

  addVideo(path) { return this.#run('add_video', resolve(path)); }
  search(query, topK = 5) { return this.#run('search', query, topK); }
  stats() { return this.#run('stats'); }
  deleteVideo(id) { return this.#run('delete_video', id); }
  vacuum() { return this.#run('vacuum'); }
}

module.exports = { PurpleDB };
