"""Model cache directory and weight management."""

from __future__ import annotations

import os
import stat
import sys
import tempfile
from pathlib import Path
from typing import Optional, Union


def get_default_model_cache_dir() -> str:
    """Returns the default directory for caching model weights.

    Priority:
    1. PURPLEDB_MODEL_DIR environment variable
    2. %LOCALAPPDATA%\\purpledb\\models (Windows)
    3. ~/.cache/purpledb/models (POSIX)
    """
    env_dir = os.environ.get("PURPLEDB_MODEL_DIR")
    if env_dir:
        return str(Path(env_dir).expanduser().resolve())

    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            base = Path(local_app_data)
        else:
            base = Path.home() / "AppData" / "Local"
        return str(base / "purpledb" / "models")
    else:
        return str(Path.home() / ".cache" / "purpledb" / "models")


def get_fastembed_temp_cache_dir() -> Optional[Path]:
    """Checks if pre-existing fastembed cache exists in temp directory."""
    temp_dir = Path(tempfile.gettempdir()) / "fastembed_cache"
    if temp_dir.exists() and (temp_dir / "models--Qdrant--clip-ViT-B-32-text").exists():
        return temp_dir
    return None


def has_model_weights(cache_dir: Union[str, Path], model: str = "clip-vit-b-32") -> bool:
    """Checks whether valid model weights exist in cache_dir."""
    p = Path(cache_dir)
    if not p.exists():
        return False

    # Check for direct ONNX model files
    direct_onnx = list(p.glob("*.onnx"))
    if direct_onnx and all(f.stat().st_size > 1000 for f in direct_onnx):
        return True

    # Check for fastembed directory structure
    text_dir = p / "models--Qdrant--clip-ViT-B-32-text"
    vision_dir = p / "models--Qdrant--clip-ViT-B-32-vision"
    if text_dir.exists() and vision_dir.exists():
        text_onnx = list(text_dir.rglob("*.onnx"))
        vision_onnx = list(vision_dir.rglob("*.onnx"))
        if text_onnx and vision_onnx:
            if all(f.stat().st_size > 1000 for f in text_onnx + vision_onnx):
                return True

    return False
