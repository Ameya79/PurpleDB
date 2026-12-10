export interface PurpleDBOpenOptions {
  /** Path to the Python interpreter containing purpledb==1.0.0. Defaults to PURPLEDB_PYTHON or python/python3. */
  python?: string;
  /** Embedding backend: 'mock' (testing) or 'clip' / 'onnx' (ONNX CLIP ViT-B/32). */
  embedder?: 'mock' | 'clip' | 'onnx';
  /** Custom directory containing downloaded CLIP ONNX weights. */
  modelDir?: string;
  /** Embedding dimensionality (used by 'mock' embedder). */
  dim?: number;
  /** Default frame extraction rate in frames per second. */
  fps?: number;
  /** Enable HNSW approximate nearest neighbor index. */
  enableHnsw?: boolean;
  /** HNSW M parameter. */
  hnswM?: number;
  /** HNSW efSearch beam width. */
  hnswEfSearch?: number;
  /** Create directory if it does not exist. */
  createIfMissing?: boolean;
  /** Fail if database already exists. */
  errorIfExists?: boolean;
  /** Keep one warm Python subprocess open across calls until close() is called. */
  persistent?: boolean;
  /** Maximum stdout byte buffer per command in bytes (default 16 MiB). */
  maxBuffer?: number;
  /** Optional per-operation timeout in milliseconds. */
  timeoutMs?: number;
}

export interface SearchOptions {
  topK?: number;
  videoId?: string;
  startSec?: number;
  endSec?: number;
}

export interface ImageSearchOptions extends SearchOptions {
  width?: number;
  height?: number;
  channels?: number;
}

export interface SyntheticVideoOptions {
  count?: number;
  fps?: number;
  width?: number;
  height?: number;
}

export interface DecodedFrameInput {
  0: Uint8Array | Buffer;
  1: number;
}

export interface MomentHit {
  video_id: string;
  moment_id: number;
  start_sec: number;
  end_sec: number;
  duration: number;
  score: number;
  thumbnail_path: string;
  caption: string;
}

export interface DatabaseStats {
  num_videos: number;
  num_moments: number;
  num_vectors: number;
  disk_size_bytes: number;
}

export class PurpleDB {
  constructor(path: string, options?: PurpleDBOpenOptions);

  /** Open a persistent session that keeps the DB handle and loaded ONNX models warm until close(). */
  static open(path: string, options?: PurpleDBOpenOptions): Promise<PurpleDB>;

  readonly isClosed: boolean;

  addVideo(videoPath: string): Promise<string>;
  addSyntheticVideo(
    videoId: string,
    countOrOptions?: number | SyntheticVideoOptions,
    fps?: number,
    width?: number,
    height?: number
  ): Promise<number>;
  addDecodedFrames(
    videoId: string,
    frameBuffers: Array<Uint8Array | Buffer | DecodedFrameInput>,
    width: number,
    height: number,
    channels?: number
  ): Promise<number>;
  search(query: string, topKOrOptions?: number | SearchOptions): Promise<MomentHit[]>;
  searchByImage(
    imagePathOrRgb: string | Uint8Array | Buffer,
    optionsOrWidth?: number | ImageSearchOptions,
    height?: number,
    channels?: number,
    topK?: number
  ): Promise<MomentHit[]>;
  stats(): Promise<DatabaseStats>;
  deleteVideo(videoId: string): Promise<void>;
  sync(): Promise<void>;
  vacuum(): Promise<void>;
  close(): Promise<void>;
  [Symbol.asyncDispose](): Promise<void>;
}

export default PurpleDB;
