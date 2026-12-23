import hashlib
import json
import os
from corpus.config import PROJECT_ROOT
from corpus.fileio import write_atomic
from corpus.prep import model_view


def main():
    root = str(PROJECT_ROOT)

    with open(os.path.join(root, "manifest.jsonl"), "rb") as f:
        entries = [json.loads(line) for line in f.read().splitlines()]

    for e in entries:
        with open(os.path.join(root, e["path"]), "rb") as f:
            data = f.read()

        if hashlib.sha256(data).hexdigest() != e["sha256"]:
            raise ValueError(f"frozen file changed: {e['path']}")

        out_dir = os.path.join(root, "prepared", "model", e["split"])
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, os.path.basename(e["path"]))
        write_atomic(out, model_view(data, e["doc_type"]))

    print(len(entries), "model files written")


if __name__ == "__main__":
    main()