"""ONNX Runtime and fastembed CLIP ViT-B/32 multimodal embedder."""

from __future__ import annotations

import io
import math
import os
from pathlib import Path
from typing import Any, List, Optional, Union

import numpy as np
from PIL import Image

from ._purpledb import Embedder
from .models import (
    get_default_model_cache_dir,
    has_model_weights,
)


def _l2_normalize_matrix(matrix: np.ndarray) -> np.ndarray:
    """Normalize rows of matrix to unit L2 norm."""
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1e-12, norms)
    return (matrix / norms).astype(np.float32)


def _l2_normalize_vector(vec: np.ndarray) -> np.ndarray:
    """Normalize 1D vector to unit L2 norm."""
    norm = np.linalg.norm(vec)
    if norm == 0 or np.isnan(norm):
        dim = len(vec) if len(vec) > 0 else 512
        return (np.ones(dim, dtype=np.float32) / math.sqrt(dim))
    return (vec / norm).astype(np.float32)


class OnnxClipEmbedder(Embedder):
    """Real ONNX Runtime CLIP ViT-B/32 multimodal embedder."""

    def __init__(
        self,
        model_dir: Optional[Union[str, Path]] = None,
        vision_model_name: str = "Qdrant/clip-ViT-B-32-vision",
        text_model_name: str = "Qdrant/clip-ViT-B-32-text",
    ) -> None:
        super().__init__()
        self.model_id = "clip-vit-b-32"
        self.dim = 512
        self.max_batch = 64

        # Model cache directory resolution
        if model_dir is not None:
            cache_path = Path(model_dir).expanduser().resolve()
            if not has_model_weights(cache_path):
                raise RuntimeError(
                    f"PurpleDB ONNX CLIP ViT-B/32 model weights not found in:\n"
                    f"  {cache_path}\n"
                    f"To download model weights, run:\n"
                    f"  python -m purpledb.download_models\n"
                    f"For unit testing without weights, open with embedder='mock'."
                )
            self._cache_dir = str(cache_path)
        else:
            default_dir = Path(get_default_model_cache_dir())

            if has_model_weights(default_dir):
                self._cache_dir = str(default_dir)
            else:
                raise RuntimeError(
                    f"PurpleDB ONNX CLIP ViT-B/32 model weights not found in:\n"
                    f"  {default_dir}\n"
                    f"To download model weights, run:\n"
                    f"  python -m purpledb.download_models\n"
                    f"For unit testing without weights, open with embedder='mock'."
                )

        try:
            from fastembed import ImageEmbedding, TextEmbedding
        except ImportError as exc:
            raise RuntimeError(
                'ONNX CLIP support requires the optional clip dependencies. '
                'Install with: pip install "purpledb[clip]"'
            ) from exc

        has_hf_snapshot = (
            (Path(self._cache_dir) / "models--Qdrant--clip-ViT-B-32-vision").exists()
            and (Path(self._cache_dir) / "models--Qdrant--clip-ViT-B-32-text").exists()
        )
        kwargs = {"cache_dir": self._cache_dir}
        if has_hf_snapshot:
            kwargs["local_files_only"] = True
        try:
            self._image_model = ImageEmbedding(model_name=vision_model_name, **kwargs)
            self._text_model = TextEmbedding(model_name=text_model_name, **kwargs)
        except TypeError:
            self._image_model = ImageEmbedding(model_name=vision_model_name, cache_dir=self._cache_dir)
            self._text_model = TextEmbedding(model_name=text_model_name, cache_dir=self._cache_dir)

    def embed_text(self, text: str) -> List[float]:
        """Embeds natural language query into 512-dim unit L2-normalized float vector."""
        if not isinstance(text, str):
            text = str(text)

        raw = list(self._text_model.embed([text]))
        if not raw:
            return [0.0] * self.dim
        vec = np.asarray(raw[0], dtype=np.float32)
        norm_vec = _l2_normalize_vector(vec)
        norm_vec = np.nan_to_num(norm_vec, nan=0.0)
        norm = np.linalg.norm(norm_vec)
        if norm > 0:
            norm_vec = norm_vec / norm
        return [float(x) for x in norm_vec]

    def embed_image(self, rgb_data: bytes, width: int, height: int) -> List[float]:
        """Embeds raw RGB byte buffer (width x height x 3) into 512-dim unit vector."""
        if width <= 0 or height <= 0:
            raise ValueError(f"Expected positive image dimensions, got {width}x{height}.")
        expected_len = width * height * 3
        if len(rgb_data) != expected_len:
            raise ValueError(
                f"Expected RGB buffer of length {expected_len} ({width}x{height}x3), "
                f"got {len(rgb_data)} bytes."
            )

        img = Image.frombytes("RGB", (width, height), rgb_data)
        matrix = self.embed_images([img])
        if len(matrix) == 0:
            return [0.0] * self.dim
        vec = matrix[0]
        vec = np.nan_to_num(vec, nan=0.0)
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        return [float(x) for x in vec]

    def embed_images(self, images: List[Any]) -> np.ndarray:
        """Embeds a list of images (PIL Image or buffer) into (N, 512) normalized matrix."""
        if not images:
            return np.empty((0, self.dim), dtype=np.float32)

        pil_images = []
        for img in images:
            if isinstance(img, Image.Image):
                pil_images.append(img.convert("RGB") if img.mode != "RGB" else img)
            elif isinstance(img, (bytes, bytearray)):
                raw_bytes = bytes(img)
                if len(raw_bytes) == 224 * 224 * 3:
                    pil_images.append(Image.frombytes("RGB", (224, 224), raw_bytes))
                else:
                    with Image.open(io.BytesIO(raw_bytes)) as opened:
                        pil_images.append(opened.convert("RGB"))
            elif isinstance(img, (str, Path)):
                with Image.open(img) as opened:
                    pil_images.append(opened.convert("RGB"))
            else:
                arr = np.asarray(img, dtype=np.uint8)
                pil_images.append(Image.fromarray(arr).convert("RGB"))

        raw = list(self._image_model.embed(pil_images))
        matrix = np.array(raw, dtype=np.float32)
        matrix = np.nan_to_num(matrix, nan=0.0)
        return _l2_normalize_matrix(matrix)
