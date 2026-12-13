"""PurpleDB Flask Integration Example.

Lightweight synchronous REST microservice using PurpleDB.
"""

import atexit
import os
from pathlib import Path
import threading
from typing import Optional
from flask import Flask, request, jsonify
import purpledb

app = Flask(__name__)

MEDIA_ROOT = Path(os.getenv("PURPLEDB_MEDIA_ROOT", "./media")).resolve()
EMBEDDER_MODE = os.getenv("PURPLEDB_EMBEDDER", "clip")
_db_lock = threading.Lock()
_db: Optional[purpledb.PurpleDB] = None


def get_db() -> purpledb.PurpleDB:
    """Lazily open the embedded database on first request (set PURPLEDB_EMBEDDER=mock for testing)."""
    global _db
    with _db_lock:
        if _db is None or _db.is_closed:
            _db = purpledb.open(
                os.getenv("PURPLEDB_PATH", "./purpledb_flask_data"),
                dim=512,
                enable_hnsw=True,
                embedder=EMBEDDER_MODE,
            )
        return _db


def _close_db() -> None:
    global _db
    with _db_lock:
        if _db is not None and not _db.is_closed:
            _db.close()
            _db = None


atexit.register(_close_db)


def _resolve_media_path(video_path: str) -> Path:
    MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    raw = Path(video_path)
    candidate = (raw if raw.is_absolute() else (MEDIA_ROOT / raw)).resolve()
    candidate.relative_to(MEDIA_ROOT)
    return candidate


@app.route("/ingest", methods=["POST"])
def ingest_video():
    """Ingest a video file from PURPLEDB_MEDIA_ROOT synchronously."""
    data = request.get_json(silent=True) or {}
    video_path = data.get("video_path")
    if not video_path or not isinstance(video_path, str):
        return jsonify({"error": "video_path is required"}), 400

    try:
        safe_path = _resolve_media_path(video_path)
    except ValueError:
        return jsonify({"error": f"video_path must stay inside PURPLEDB_MEDIA_ROOT ({MEDIA_ROOT})"}), 400

    if not safe_path.is_file():
        return jsonify({"error": "Video file not found inside media root"}), 404

    try:
        video_id = get_db().add_video(str(safe_path))
        return jsonify({"status": "ok", "video_id": video_id}), 201
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/search", methods=["GET"])
def search():
    """Natural language video search endpoint."""
    q = request.args.get("q", "")
    if not q:
        return jsonify({"error": "Query parameter 'q' is required"}), 400

    try:
        top_k = max(1, min(100, int(request.args.get("top_k", 5))))
        start_sec = float(request.args.get("start_sec", -1.0))
        end_sec = float(request.args.get("end_sec", -1.0))
    except ValueError:
        return jsonify({"error": "Invalid numeric search parameter"}), 400
    video_id = request.args.get("video_id", None)

    try:
        hits = get_db().search(
            query=q,
            top_k=top_k,
            video_id=video_id,
            start_sec=start_sec,
            end_sec=end_sec,
        )
        return jsonify({"query": q, "results": [h.to_dict() for h in hits]}), 200
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/stats", methods=["GET"])
def stats():
    """Return database statistics."""
    try:
        st = get_db().stats()
        return jsonify(st.to_dict()), 200
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/videos/<video_id>", methods=["DELETE"])
def delete_video(video_id: str):
    """Delete video and cascades O(1) tombstones."""
    try:
        get_db().delete_video(video_id)
        return jsonify({"status": "ok", "message": f"Deleted {video_id}"}), 200
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)

