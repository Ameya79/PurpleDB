import json
import sys

import purpledb


def main():
    path, embedder, operation, payload = sys.argv[1:]
    if purpledb.__version__ != "1.0.0":
        raise RuntimeError("The purpledb npm client requires purpledb==1.0.0")
    args = json.loads(payload)
    with purpledb.open(path, embedder=embedder) as db:
        methods = {
            "add_video": db.add_video,
            "search": db.search,
            "stats": db.stats,
            "delete_video": db.delete_video,
            "vacuum": db.vacuum,
        }
        result = methods[operation](*args)
        if operation == "stats":
            result = result.to_dict()
        elif operation == "search":
            result = [hit.to_dict() for hit in result]
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
