import base64
import json
import os
from pathlib import Path
import sys


def _strip_cwd_from_sys_path() -> None:
    """Prevent accidental imports from CWD while keeping user site-packages and PYTHONPATH."""
    try:
        cwd = os.path.realpath(os.getcwd())
    except OSError:
        return
    cleaned = []
    for idx, entry in enumerate(sys.path):
        if entry == "":
            continue
        if idx > 0:
            try:
                if os.path.realpath(entry) == cwd:
                    continue
            except OSError:
                pass
        cleaned.append(entry)
    sys.path[:] = cleaned


_strip_cwd_from_sys_path()

import purpledb


def _expected_version() -> str:
    pkg_json = Path(__file__).with_name("package.json")
    if pkg_json.is_file():
        data = json.loads(pkg_json.read_text(encoding="utf-8"))
        version = data.get("version")
        if isinstance(version, str) and version:
            return version
    return "1.0.0"


def _verify_engine_version() -> None:
    expected = _expected_version()
    if purpledb.__version__ != expected:
        raise RuntimeError(
            f"The purpledb npm client requires purpledb=={expected}, found {purpledb.__version__}"
        )


def _normalize_open_options(raw_opts: dict | None) -> dict:
    opts = dict(raw_opts or {})
    allowed = {
        "create_if_missing",
        "error_if_exists",
        "dim",
        "enable_hnsw",
        "hnsw_m",
        "hnsw_ef_search",
        "fps",
        "embedder",
        "model_dir",
    }
    return {k: v for k, v in opts.items() if k in allowed and v is not None}


def _dispatch(db: "purpledb.PurpleDB", operation: str, args: list):
    if operation == "add_video":
        if len(args) != 1:
            raise ValueError("add_video requires [video_path]")
        return db.add_video(args[0])

    if operation == "add_synthetic_video":
        return db.add_synthetic_video(*args)

    if operation == "add_decoded_frames":
        if len(args) not in (4, 5):
            raise ValueError("add_decoded_frames requires (video_id, frames, width, height[, channels])")
        video_id, raw_frames, width, height = args[:4]
        channels = args[4] if len(args) == 5 else 3
        decoded = []
        for item in raw_frames:
            if isinstance(item, dict):
                raw_bytes = base64.b64decode(item["bytes_b64"])
                if "timestamp_sec" in item and item["timestamp_sec"] is not None:
                    decoded.append((raw_bytes, float(item["timestamp_sec"])))
                else:
                    decoded.append(raw_bytes)
            else:
                decoded.append(base64.b64decode(item))
        return db.add_decoded_frames(video_id, decoded, width, height, channels)

    if operation == "search":
        hits = db.search(*args)
        return [hit.to_dict() for hit in hits]

    if operation == "search_by_image":
        if not args or not isinstance(args[0], dict):
            raise ValueError("search_by_image requires descriptor dictionary")
        spec = args[0]
        top_k = spec.get("top_k", 5)
        video_id = spec.get("video_id")
        start_sec = spec.get("start_sec", -1.0)
        end_sec = spec.get("end_sec", -1.0)
        if "path" in spec and spec["path"] is not None:
            hits = db.search_by_image(
                spec["path"],
                top_k=top_k,
                video_id=video_id,
                start_sec=start_sec,
                end_sec=end_sec,
            )
        elif "bytes_b64" in spec:
            rgb_bytes = base64.b64decode(spec["bytes_b64"])
            width = spec.get("width")
            height = spec.get("height")
            channels = spec.get("channels", 3)
            if width is not None and height is not None:
                hits = db.search_by_image(
                    rgb_bytes,
                    width=width,
                    height=height,
                    channels=channels,
                    top_k=top_k,
                    video_id=video_id,
                    start_sec=start_sec,
                    end_sec=end_sec,
                )
            else:
                hits = db.search_by_image(
                    rgb_bytes,
                    top_k=top_k,
                    video_id=video_id,
                    start_sec=start_sec,
                    end_sec=end_sec,
                )
        else:
            raise ValueError("search_by_image requires 'path' or 'bytes_b64'")
        return [hit.to_dict() for hit in hits]

    if operation == "stats":
        if args:
            raise ValueError("stats takes no arguments")
        return db.stats().to_dict()

    if operation == "delete_video":
        if len(args) != 1:
            raise ValueError("delete_video requires [video_id]")
        db.delete_video(args[0])
        return None

    if operation == "sync":
        if args:
            raise ValueError("sync takes no arguments")
        db.sync()
        return None

    if operation == "vacuum":
        if args:
            raise ValueError("vacuum takes no arguments")
        db.vacuum()
        return None

    raise ValueError(f"Unsupported operation: {operation}")


def _run_oneshot(req: dict) -> None:
    _verify_engine_version()
    path = req["path"]
    open_opts = _normalize_open_options(req.get("options"))
    if "embedder" in req and "embedder" not in open_opts:
        open_opts["embedder"] = req["embedder"]
    operation = req["operation"]
    args = req.get("args", [])
    with purpledb.open(path, **open_opts) as db:
        result = _dispatch(db, operation, args)
    sys.stdout.write(json.dumps(result, allow_nan=False) + "\n")
    sys.stdout.flush()


def _run_stdio(init_req: dict) -> None:
    _verify_engine_version()
    path = init_req["path"]
    open_opts = _normalize_open_options(init_req.get("options"))
    if "embedder" in init_req and "embedder" not in open_opts:
        open_opts["embedder"] = init_req["embedder"]

    try:
        db = purpledb.open(path, **open_opts)
    except Exception as exc:
        sys.stdout.write(
            json.dumps({"ok": False, "error": str(exc), "errorType": type(exc).__name__}, allow_nan=False)
            + "\n"
        )
        sys.stdout.flush()
        return

    sys.stdout.write(json.dumps({"ok": True, "ready": True}, allow_nan=False) + "\n")
    sys.stdout.flush()

    try:
        for line in sys.stdin:
            stripped = line.strip()
            if not stripped:
                continue
            try:
                req = json.loads(stripped)
                req_id = req.get("id")
                operation = req.get("operation")
                args = req.get("args", [])
                if operation == "close":
                    db.close()
                    sys.stdout.write(
                        json.dumps({"id": req_id, "ok": True, "result": None}, allow_nan=False) + "\n"
                    )
                    sys.stdout.flush()
                    break
                result = _dispatch(db, operation, args)
                resp = {"id": req_id, "ok": True, "result": result}
            except Exception as exc:
                resp = {
                    "id": req.get("id") if isinstance(locals().get("req"), dict) else None,
                    "ok": False,
                    "error": str(exc),
                    "errorType": type(exc).__name__,
                }
            sys.stdout.write(json.dumps(resp, allow_nan=False) + "\n")
            sys.stdout.flush()
    finally:
        if not db.is_closed:
            db.close()


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "--oneshot"
    if mode == "--stdio":
        init_line = sys.stdin.readline()
        if not init_line:
            return
        _run_stdio(json.loads(init_line))
        return

    if mode == "--oneshot":
        payload = sys.stdin.read()
        if not payload:
            raise ValueError("Missing worker request payload on stdin")
        _run_oneshot(json.loads(payload))
        return

    # Legacy argv fallback if called directly
    if len(sys.argv) >= 5:
        path, embedder, operation, payload = sys.argv[1:5]
        _run_oneshot({
            "path": path,
            "embedder": embedder,
            "operation": operation,
            "args": json.loads(payload),
        })
        return

    raise ValueError(f"Invalid worker arguments: {sys.argv[1:]}")


if __name__ == "__main__":
    main()
