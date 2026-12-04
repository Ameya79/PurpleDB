"""PurpleDB: Embedded multimodal database for semantic video and image search."""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

# On Windows Python 3.8+, register the package directory for dependent DLLs
_pkg_dir = Path(__file__).resolve().parent
if sys.platform == "win32" and hasattr(os, "add_dll_directory"):
    try:
        os.add_dll_directory(str(_pkg_dir))
    except Exception:
        pass

from ._purpledb import (
    DatabaseStats,
    Embedder,
    MockEmbedder,
    MockEmbedderOptions,
    MomentHit,
    PurpleDBEngine,
)
from .embedder import OnnxClipEmbedder

__version__ = "1.0.0"
__all__ = [
    "open",
    "PurpleDB",
    "MomentHit",
    "DatabaseStats",
    "Embedder",
    "MockEmbedder",
    "MockEmbedderOptions",
    "OnnxClipEmbedder",
    "__version__",
]


def _generate_semantic_image(video_id: str, width: int = 224, height: int = 224) -> bytes:
    """Renders semantic visual patterns and descriptive labels using PIL."""
    from PIL import Image, ImageDraw

    themes = {
        "img_dog": ((200, 150, 80), "golden retriever dog puppy canine pet", "golden retriever dog"),
        "img_car": ((70, 70, 70), "automobile sedan vehicle modern car", "automobile car"),
        "img_airplane": ((100, 180, 240), "airliner flying airplane jet aircraft in sky", "airliner flying airplane"),
        "img_pizza": ((230, 140, 40), "cheesy slice of pizza delicious hot food", "cheesy slice of pizza"),
        "img_truck": ((50, 100, 50), "heavy cargo truck delivery lorry transport", "cargo truck lorry"),
        "car_red": ((230, 30, 30), "shiny red sports car racing fast automobile", "shiny red sports car"),
        "car_blue": ((30, 100, 230), "shiny blue luxury sedan vehicle automobile", "shiny blue vehicle"),
        "img_target": ((180, 50, 180), "distinct target concept primary subject", "distinct target concept"),
        "img_distractor": ((128, 128, 128), "unrelated distractor background scenery", "distractor background"),
        "img_kitchen": ((220, 210, 190), "cozy home kitchen dining room cookware", "kitchen dining room"),
    }

    if video_id in themes:
        bg, text1, text2 = themes[video_id]
    elif video_id.startswith("item_"):
        idx = video_id.split("_")[-1]
        import hashlib
        h = int(hashlib.md5(video_id.encode()).hexdigest()[:6], 16)
        r = (h >> 16) & 0xFF
        g = (h >> 8) & 0xFF
        b = h & 0xFF
        bg = (r, g, b)
        text1 = f"item {idx} distinct product object {idx}"
        text2 = f"item {idx}"
    else:
        clean = video_id.replace("img_", "").replace("vid_", "").replace("_", " ")
        bg = (120, 140, 160)
        text1 = clean
        text2 = video_id

    img = Image.new("RGB", (width, height), color=bg)
    draw = ImageDraw.Draw(img)
    draw.text((15, max(10, height // 4)), text1, fill=(255, 255, 255))
    draw.text((15, max(20, height // 2)), text2, fill=(255, 255, 255))
    draw.text((15, max(30, 3 * height // 4)), video_id, fill=(255, 255, 255))
    return img.tobytes()


class PurpleDB:
    """PurpleDB multimodal database client."""

    def __init__(
        self,
        db_path: str,
        create_if_missing: bool = True,
        error_if_exists: bool = False,
        dim: int = 512,
        enable_hnsw: bool = True,
        hnsw_m: int = 16,
        hnsw_ef_search: int = 64,
        fps: float = 1.0,
        embedder: Optional[Union[str, Embedder]] = "mock",
        model_dir: Optional[Union[str, Path]] = None,
    ) -> None:
        self._is_onnx = False
        c_embedder: Optional[Embedder] = None

        if embedder is None or embedder == "mock":
            emb_opts = MockEmbedderOptions()
            emb_opts.dim = dim
            c_embedder = MockEmbedder(emb_opts)
            self._is_onnx = False
        elif isinstance(embedder, str):
            low = embedder.lower().strip()
            if low in ("clip", "onnx"):
                c_embedder = OnnxClipEmbedder(model_dir=model_dir)
                self._is_onnx = True
            elif low == "mock":
                emb_opts = MockEmbedderOptions()
                emb_opts.dim = dim
                c_embedder = MockEmbedder(emb_opts)
                self._is_onnx = False
            else:
                raise ValueError(
                    f"Unsupported embedder '{embedder}'. Supported values: 'mock', 'clip', 'onnx', or an Embedder instance."
                )
        elif isinstance(embedder, Embedder):
            c_embedder = embedder
            self._is_onnx = not isinstance(embedder, MockEmbedder)
        else:
            raise ValueError(
                f"Invalid embedder argument of type {type(embedder).__name__}. Expected string or Embedder instance."
            )

        self._engine = PurpleDBEngine(
            db_path=str(db_path),
            create_if_missing=create_if_missing,
            error_if_exists=error_if_exists,
            dim=dim,
            enable_hnsw=enable_hnsw,
            hnsw_m=hnsw_m,
            hnsw_ef_search=hnsw_ef_search,
            fps=fps,
            custom_embedder=c_embedder,
        )

    def add_video(self, video_path: Union[str, Path]) -> str:
        """Ingests a video file into the database and returns its content-addressed video_id.

        The video file is processed by an isolated ffmpeg worker, embedded into
        vector representations, clustered into moments, and durably written.
        """
        return self._engine.add_video(str(video_path))

    def add_synthetic_video(
        self,
        video_id: str,
        count: int = 10,
        fps: float = 1.0,
        width: int = 224,
        height: int = 224,
    ) -> int:
        """Generates and ingests synthetic frames for testing and verification."""
        if self._is_onnx:
            frame_bytes = _generate_semantic_image(video_id, width, height)
            frame_list = [(frame_bytes, float(i) / fps) for i in range(count)]
            return self._engine.add_decoded_frames(
                video_id=video_id,
                frame_buffers=frame_list,
                width=width,
                height=height,
                channels=3,
            )
        else:
            return self._engine.add_synthetic_video(
                video_id=video_id, count=count, fps=fps, width=width, height=height
            )

    def add_decoded_frames(
        self,
        video_id: str,
        frame_buffers: List[Any],
        width: int,
        height: int,
        channels: int = 3,
    ) -> int:
        """Directly ingests pre-decoded frame byte buffers."""
        return self._engine.add_decoded_frames(
            video_id=video_id,
            frame_buffers=frame_buffers,
            width=width,
            height=height,
            channels=channels,
        )

    def search(
        self,
        query: str,
        top_k: int = 5,
        video_id: Optional[str] = None,
        start_sec: float = -1.0,
        end_sec: float = -1.0,
        filter: Optional[Dict[str, Any]] = None,
    ) -> List[MomentHit]:
        """Searches video moments using natural language query with optional temporal/video filtering.

        Args:
            query: Natural language search string (e.g. "red sports car drifting").
            top_k: Maximum number of ranked results to return.
            video_id: Optional video ID filter to restrict search to a specific video.
            start_sec: Optional start timestamp bound in seconds (-1 for unbounded).
            end_sec: Optional end timestamp bound in seconds (-1 for unbounded).
            filter: Optional dictionary filter {"video_id", "start_sec", "end_sec"}.

        Returns:
            List of scored MomentHit instances ranked by cosine similarity.
        """
        eff_video_id, eff_start, eff_end = self._resolve_filters(video_id, start_sec, end_sec, filter)
        return self._engine.search(
            query=query,
            top_k=top_k,
            video_id=eff_video_id,
            start_sec=eff_start,
            end_sec=eff_end,
        )

    @staticmethod
    def _resolve_filters(
        video_id: Optional[str],
        start_sec: float,
        end_sec: float,
        filter_dict: Optional[Dict[str, Any]],
    ) -> tuple[str, float, float]:
        eff_video_id = video_id or ""
        eff_start = float(start_sec)
        eff_end = float(end_sec)
        if filter_dict is not None:
            if not isinstance(filter_dict, dict):
                raise TypeError("filter must be a dict with optional keys: video_id, start_sec, end_sec")
            unknown = set(filter_dict.keys()) - {"video_id", "start_sec", "end_sec"}
            if unknown:
                raise ValueError(f"Unsupported filter keys: {sorted(unknown)}")
            if not eff_video_id and filter_dict.get("video_id"):
                eff_video_id = str(filter_dict["video_id"])
            if eff_start < 0.0 and filter_dict.get("start_sec") is not None:
                eff_start = float(filter_dict["start_sec"])
            if eff_end < 0.0 and filter_dict.get("end_sec") is not None:
                eff_end = float(filter_dict["end_sec"])
        return eff_video_id, eff_start, eff_end

    def search_by_image(
        self,
        rgb_data: Any,
        width: Optional[int] = None,
        height: Optional[int] = None,
        channels: int = 3,
        top_k: int = 5,
        video_id: Optional[str] = None,
        start_sec: float = -1.0,
        end_sec: float = -1.0,
        filter: Optional[Dict[str, Any]] = None,
    ) -> List[MomentHit]:
        """Searches video moments matching a visual query image.

        Accepts either raw RGB buffers `(rgb_data, width, height, channels=3)` or a
        high-level image input (file path, `PIL.Image.Image`, `(H, W, 3)` numpy array,
        or encoded JPEG/PNG bytes) without specifying dimensions explicitly.
        """
        eff_video_id, eff_start, eff_end = self._resolve_filters(video_id, start_sec, end_sec, filter)

        if width is not None or height is not None:
            if width is None or height is None:
                raise ValueError("Both width and height must be specified for raw RGB buffers")
            return self._engine.search_by_image(
                rgb_buffer=rgb_data,
                width=width,
                height=height,
                channels=channels,
                top_k=top_k,
                video_id=eff_video_id,
                start_sec=eff_start,
                end_sec=eff_end,
            )

        from PIL import Image

        if isinstance(rgb_data, (str, Path)):
            with Image.open(rgb_data) as img:
                rgb_img = img.convert("RGB")
                img_w, img_h = rgb_img.size
                raw_bytes = rgb_img.tobytes()
        elif isinstance(rgb_data, Image.Image):
            rgb_img = rgb_data.convert("RGB") if rgb_data.mode != "RGB" else rgb_data
            img_w, img_h = rgb_img.size
            raw_bytes = rgb_img.tobytes()
        elif hasattr(rgb_data, "shape") and hasattr(rgb_data, "dtype"):
            import numpy as np

            arr = np.asarray(rgb_data)
            if arr.ndim == 2:
                pil_img = Image.fromarray(arr).convert("RGB")
                img_w, img_h = pil_img.size
                raw_bytes = pil_img.tobytes()
            elif arr.ndim == 3 and arr.shape[2] >= 3:
                arr = np.ascontiguousarray(arr[:, :, :3], dtype=np.uint8)
                img_h, img_w, _ = arr.shape
                raw_bytes = arr.tobytes()
            else:
                raise ValueError(f"Expected 2D or 3D RGB numpy array, got shape {arr.shape}")
        elif isinstance(rgb_data, (bytes, bytearray)):
            with Image.open(io.BytesIO(rgb_data)) as img:
                rgb_img = img.convert("RGB")
                img_w, img_h = rgb_img.size
                raw_bytes = rgb_img.tobytes()
        else:
            raise ValueError(
                "Provide either (rgb_data, width, height) or an image path, PIL.Image, ndarray, or encoded image bytes"
            )

        return self._engine.search_by_image(
            rgb_buffer=raw_bytes,
            width=img_w,
            height=img_h,
            channels=3,
            top_k=top_k,
            video_id=eff_video_id,
            start_sec=eff_start,
            end_sec=eff_end,
        )

    def delete_video(self, video_id: str) -> None:
        """Deletes a video and cascades O(1) tombstones across vectors and LSM metadata."""
        self._engine.delete_video(video_id)

    def stats(self) -> DatabaseStats:
        """Retrieves global database storage and index statistics."""
        return self._engine.stats()

    def sync(self) -> None:
        """Flushes MemTables and syncs WAL and vector segments to durable disk."""
        self._engine.sync()

    def vacuum(self) -> None:
        """Rebuilds the vector index omitting tombstones and compacts LSM storage."""
        self._engine.vacuum()

    def close(self) -> None:
        """Flushes and closes database handles, releasing locks."""
        self._engine.close()

    @property
    def is_closed(self) -> bool:
        """True if the database handle has been closed."""
        return self._engine.is_closed()

    def __enter__(self) -> "PurpleDB":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()


def open(
    db_path: Union[str, Path],
    create_if_missing: bool = True,
    error_if_exists: bool = False,
    dim: int = 512,
    enable_hnsw: bool = True,
    hnsw_m: int = 16,
    hnsw_ef_search: int = 64,
    fps: float = 1.0,
    embedder: Optional[Union[str, Embedder]] = "mock",
    model_dir: Optional[Union[str, Path]] = None,
) -> PurpleDB:
    """Opens or creates an embedded PurpleDB database instance.

    Usage:
        import purpledb

        with purpledb.open("./mydb", embedder="clip") as db:
            db.add_video("drone_footage.mp4")
            results = db.search("drone flying above pine trees", top_k=5)
            for hit in results:
                print(hit.video_id, hit.start_sec, hit.end_sec, hit.score)
    """
    return PurpleDB(
        db_path=str(db_path),
        create_if_missing=create_if_missing,
        error_if_exists=error_if_exists,
        dim=dim,
        enable_hnsw=enable_hnsw,
        hnsw_m=hnsw_m,
        hnsw_ef_search=hnsw_ef_search,
        fps=fps,
        embedder=embedder,
        model_dir=model_dir,
    )
