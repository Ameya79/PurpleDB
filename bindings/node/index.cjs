'use strict';

const { spawn } = require('node:child_process');
const { join, resolve } = require('node:path');
const { createInterface } = require('node:readline');

const worker = join(__dirname, 'worker.py');
const DEFAULT_MAX_OUTPUT_BYTES = 16 * 1024 * 1024;

function defaultPythonExecutable() {
  return process.env.PURPLEDB_PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
}

function buildEngineOptions(options = {}) {
  return {
    embedder: options.embedder ?? 'mock',
    model_dir: options.modelDir != null ? resolve(String(options.modelDir)) : undefined,
    dim: options.dim,
    fps: options.fps,
    enable_hnsw: options.enableHnsw,
    hnsw_m: options.hnswM,
    hnsw_ef_search: options.hnswEfSearch,
    create_if_missing: options.createIfMissing,
    error_if_exists: options.errorIfExists,
  };
}

function formatWorkerError(prefix, code, stderr) {
  const detail = (stderr || '').trim();
  const base = detail || `worker exited with code ${code}`;
  if (detail.includes("No module named 'purpledb'")) {
    return new Error(`${prefix}: ${base}. Install the Python engine with: python -m pip install purpledb==1.0.0`);
  }
  return new Error(`${prefix}: ${base}`);
}

function normalizeFrameEntry(entry) {
  if (Array.isArray(entry)) {
    const [buf, ts] = entry;
    return {
      bytes_b64: Buffer.from(buf).toString('base64'),
      timestamp_sec: ts,
    };
  }
  return Buffer.from(entry).toString('base64');
}

class PurpleDB {
  #pending = Promise.resolve();
  #path;
  #python;
  #engineOptions;
  #persistent;
  #maxBuffer;
  #timeoutMs;
  #child = null;
  #rl = null;
  #readyPromise = null;
  #closed = false;
  #nextReqId = 1;
  #inflight = new Map();
  #exitHandler = null;
  #exitPromise = null;

  constructor(path, options = {}) {
    if (!path || typeof path !== 'string') {
      throw new TypeError('Database path must be a non-empty string');
    }
    this.#path = resolve(path);
    this.#python = options.python || defaultPythonExecutable();
    this.#engineOptions = buildEngineOptions(options);
    this.#persistent = Boolean(options.persistent);
    this.#maxBuffer = options.maxBuffer || DEFAULT_MAX_OUTPUT_BYTES;
    this.#timeoutMs = options.timeoutMs || 0;
  }

  static async open(path, options = {}) {
    const db = new PurpleDB(path, { ...options, persistent: true });
    await db.#ensurePersistentReady();
    return db;
  }

  get isClosed() {
    return this.#closed;
  }

  async #ensurePersistentReady() {
    if (this.#closed) {
      throw new Error('Database is closed');
    }
    if (this.#readyPromise) {
      return this.#readyPromise;
    }

    this.#readyPromise = new Promise((resolveReady, rejectReady) => {
      let settled = false;
      let stderr = '';
      let lineBytes = 0;
      let openTimer = null;

      const child = spawn(this.#python, [worker, '--stdio'], {
        windowsHide: true,
        stdio: ['pipe', 'pipe', 'pipe'],
      });
      this.#child = child;
      this.#exitPromise = new Promise((resolveExit) => {
        child.once('exit', () => resolveExit());
      });

      const failAll = (err) => {
        if (openTimer) {
          clearTimeout(openTimer);
          openTimer = null;
        }
        if (!settled) {
          settled = true;
          rejectReady(err);
        }
        for (const entry of this.#inflight.values()) {
          entry.reject(err);
        }
        this.#inflight.clear();
        this.#cleanupChildHandles();
      };

      if (this.#timeoutMs > 0) {
        openTimer = setTimeout(() => {
          try { child.kill(); } catch (_) {}
          failAll(new Error(`PurpleDB persistent open timed out after ${this.#timeoutMs} ms`));
        }, this.#timeoutMs);
      }

      const onProcessExit = () => {
        if (this.#child && !this.#child.killed) {
          try { this.#child.kill(); } catch (_) {}
        }
      };
      this.#exitHandler = onProcessExit;
      process.once('exit', onProcessExit);

      child.stderr.on('data', (chunk) => {
        if (stderr.length < 64 * 1024) {
          stderr += chunk.toString('utf8');
        }
      });

      child.stdout.on('data', (chunk) => {
        for (let i = 0; i < chunk.length; i += 1) {
          if (chunk[i] === 0x0a) {
            lineBytes = 0;
          } else {
            lineBytes += 1;
            if (lineBytes > this.#maxBuffer) {
              try { child.kill(); } catch (_) {}
              failAll(new Error(`PurpleDB persistent response exceeded maxBuffer (${this.#maxBuffer} bytes)`));
              return;
            }
          }
        }
      });

      child.on('error', (err) => {
        failAll(new Error(`Failed to start Python worker (${this.#python}): ${err.message}`));
      });

      child.on('exit', (code) => {
        const err = this.#closed
          ? new Error('Database is closed')
          : formatWorkerError('PurpleDB persistent worker terminated', code, stderr);
        failAll(err);
      });

      const rl = createInterface({ input: child.stdout, crlfDelay: Infinity });
      this.#rl = rl;

      rl.on('line', (line) => {
        if (!line) return;
        if (Buffer.byteLength(line, 'utf8') > this.#maxBuffer) {
          try { child.kill(); } catch (_) {}
          failAll(new Error(`PurpleDB persistent response exceeded maxBuffer (${this.#maxBuffer} bytes)`));
          return;
        }
        let msg;
        try {
          msg = JSON.parse(line);
        } catch (err) {
          failAll(new Error(`Malformed worker response: ${err.message}`));
          return;
        }
        if (!settled) {
          settled = true;
          if (openTimer) {
            clearTimeout(openTimer);
            openTimer = null;
          }
          if (msg.ok) {
            resolveReady();
          } else {
            const openErr = new Error(msg.error || 'Failed to open PurpleDB');
            try { child.kill(); } catch (_) {}
            rejectReady(openErr);
          }
          return;
        }
        const pendingReq = this.#inflight.get(msg.id);
        if (!pendingReq) return;
        this.#inflight.delete(msg.id);
        if (msg.ok) {
          pendingReq.resolve(msg.result);
        } else {
          pendingReq.reject(new Error(msg.error || 'PurpleDB operation failed'));
        }
      });

      const handshake = JSON.stringify({
        path: this.#path,
        embedder: this.#engineOptions.embedder,
        options: this.#engineOptions,
      });
      child.stdin.write(`${handshake}\n`);
    });

    try {
      await this.#readyPromise;
    } catch (err) {
      this.#readyPromise = null;
      throw err;
    }
  }

  #cleanupChildHandles() {
    if (this.#exitHandler) {
      process.removeListener('exit', this.#exitHandler);
      this.#exitHandler = null;
    }
    if (this.#rl) {
      try { this.#rl.close(); } catch (_) {}
      this.#rl = null;
    }
    this.#child = null;
    this.#readyPromise = null;
  }

  #runOneshot(operation, args) {
    return new Promise((resolveOp, rejectOp) => {
      const child = spawn(this.#python, [worker, '--oneshot'], {
        windowsHide: true,
        stdio: ['pipe', 'pipe', 'pipe'],
      });

      const chunks = [];
      let totalBytes = 0;
      let stderr = '';
      let done = false;
      let timer = null;

      const finish = (err, val) => {
        if (done) return;
        done = true;
        if (timer) clearTimeout(timer);
        if (err) rejectOp(err);
        else resolveOp(val);
      };

      if (this.#timeoutMs > 0) {
        timer = setTimeout(() => {
          try { child.kill(); } catch (_) {}
          finish(new Error(`PurpleDB ${operation} timed out after ${this.#timeoutMs} ms`));
        }, this.#timeoutMs);
      }

      child.stdout.on('data', (chunk) => {
        totalBytes += chunk.length;
        if (totalBytes > this.#maxBuffer) {
          try { child.kill(); } catch (_) {}
          finish(new Error(`PurpleDB ${operation} output exceeded maxBuffer (${this.#maxBuffer} bytes)`));
          return;
        }
        chunks.push(chunk);
      });

      child.stderr.on('data', (chunk) => {
        if (stderr.length < 64 * 1024) {
          stderr += chunk.toString('utf8');
        }
      });

      child.on('error', (err) => {
        finish(new Error(`Failed to start Python worker (${this.#python}): ${err.message}`));
      });

      child.on('close', (code) => {
        if (done) return;
        const stdout = Buffer.concat(chunks).toString('utf8').trim();
        if (code !== 0) {
          finish(formatWorkerError(`PurpleDB ${operation} failed`, code, stderr));
          return;
        }
        try {
          finish(null, JSON.parse(stdout));
        } catch (err) {
          finish(new Error(`Invalid JSON output from PurpleDB ${operation}: ${err.message}`));
        }
      });

      const payload = JSON.stringify({
        path: this.#path,
        embedder: this.#engineOptions.embedder,
        options: this.#engineOptions,
        operation,
        args,
      });
      child.stdin.end(payload);
    });
  }

  async #runPersistent(operation, args) {
    await this.#ensurePersistentReady();
    if (!this.#child || this.#child.killed) {
      throw new Error('PurpleDB worker is not running');
    }
    const id = this.#nextReqId++;
    return new Promise((resolveOp, rejectOp) => {
      let timer = null;
      if (this.#timeoutMs > 0) {
        timer = setTimeout(() => {
          this.#inflight.delete(id);
          const timedOutChild = this.#child;
          this.#cleanupChildHandles();
          if (timedOutChild && !timedOutChild.killed) {
            try { timedOutChild.kill(); } catch (_) {}
          }
          if (timedOutChild && timedOutChild.stdin) {
            try { timedOutChild.stdin.destroy(); } catch (_) {}
          }
          rejectOp(new Error(`PurpleDB ${operation} timed out after ${this.#timeoutMs} ms`));
        }, this.#timeoutMs);
      }
      this.#inflight.set(id, {
        resolve: (val) => {
          if (timer) clearTimeout(timer);
          resolveOp(val);
        },
        reject: (err) => {
          if (timer) clearTimeout(timer);
          rejectOp(err);
        },
      });
      this.#child.stdin.write(`${JSON.stringify({ id, operation, args })}\n`);
    });
  }

  #run(operation, ...args) {
    const next = this.#pending.then(async () => {
      if (this.#closed) {
        throw new Error('Database is closed');
      }
      if (this.#persistent) {
        return this.#runPersistent(operation, args);
      }
      return this.#runOneshot(operation, args);
    });
    this.#pending = next.catch(() => {});
    return next;
  }

  addVideo(videoPath) {
    return this.#run('add_video', resolve(String(videoPath)));
  }

  addSyntheticVideo(videoId, countOrOptions = 10, fps = 1.0, width = 224, height = 224) {
    if (countOrOptions && typeof countOrOptions === 'object') {
      const opts = countOrOptions;
      return this.#run(
        'add_synthetic_video',
        String(videoId),
        opts.count ?? 10,
        opts.fps ?? 1.0,
        opts.width ?? 224,
        opts.height ?? 224
      );
    }
    return this.#run('add_synthetic_video', String(videoId), countOrOptions, fps, width, height);
  }

  addDecodedFrames(videoId, frameBuffers, width, height, channels = 3) {
    const encoded = Array.from(frameBuffers, normalizeFrameEntry);
    return this.#run('add_decoded_frames', String(videoId), encoded, width, height, channels);
  }

  search(query, topKOrOptions = 5) {
    if (topKOrOptions && typeof topKOrOptions === 'object') {
      const opts = topKOrOptions;
      return this.#run(
        'search',
        String(query),
        opts.topK ?? 5,
        opts.videoId ?? opts.video_id ?? null,
        opts.startSec ?? opts.start_sec ?? -1.0,
        opts.endSec ?? opts.end_sec ?? -1.0
      );
    }
    return this.#run('search', String(query), topKOrOptions);
  }

  searchByImage(imageOrBuffer, optionsOrWidth = {}, heightArg, channelsArg = 3, topKArg = 5) {
    let descriptor;
    if (typeof optionsOrWidth === 'number') {
      descriptor = {
        bytes_b64: Buffer.from(imageOrBuffer).toString('base64'),
        width: optionsOrWidth,
        height: heightArg,
        channels: channelsArg,
        top_k: topKArg,
      };
    } else if (typeof imageOrBuffer === 'string') {
      const opts = optionsOrWidth || {};
      descriptor = {
        path: resolve(imageOrBuffer),
        top_k: opts.topK ?? 5,
        video_id: opts.videoId ?? opts.video_id ?? null,
        start_sec: opts.startSec ?? opts.start_sec ?? -1.0,
        end_sec: opts.endSec ?? opts.end_sec ?? -1.0,
      };
    } else {
      const opts = optionsOrWidth || {};
      descriptor = {
        bytes_b64: Buffer.from(imageOrBuffer).toString('base64'),
        width: opts.width,
        height: opts.height,
        channels: opts.channels ?? 3,
        top_k: opts.topK ?? 5,
        video_id: opts.videoId ?? opts.video_id ?? null,
        start_sec: opts.startSec ?? opts.start_sec ?? -1.0,
        end_sec: opts.endSec ?? opts.end_sec ?? -1.0,
      };
    }
    return this.#run('search_by_image', descriptor);
  }

  stats() {
    return this.#run('stats');
  }

  deleteVideo(id) {
    return this.#run('delete_video', String(id));
  }

  sync() {
    return this.#run('sync');
  }

  vacuum() {
    return this.#run('vacuum');
  }

  close() {
    const next = this.#pending.then(async () => {
      if (this.#closed) return;
      const exitPromise = this.#exitPromise;
      if (this.#persistent && this.#child && !this.#child.killed) {
        try {
          await this.#runPersistent('close', []);
        } catch (_) {
          try { this.#child.kill(); } catch (_) {}
        }
        try { this.#child.stdin.end(); } catch (_) {}
        this.#cleanupChildHandles();
      }
      if (exitPromise) {
        await exitPromise;
        this.#exitPromise = null;
      }
      this.#closed = true;
    });
    this.#pending = next.catch(() => {});
    return next;
  }

  async [Symbol.asyncDispose]() {
    await this.close();
  }
}

module.exports = { PurpleDB };
