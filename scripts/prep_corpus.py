import hashlib
import json
import os
from corpus.config import PROJECT_ROOT
from corpus.fileio import write_atomic
from corpus.prep import model_view
from corpus import oracle
from corpus.prep import parse_xhtml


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

        if e["doc_type"] == "10-Q":
            facts = oracle.extract_facts(parse_xhtml(data))
            oracle.check_duplicates(facts)
            lines = [json.dumps(oracle.to_json_record(f), sort_keys=True) + "\n" for f in facts]
            oracle_dir = os.path.join(root, "prepared", "oracle", e["split"])
            os.makedirs(oracle_dir, exist_ok=True)
            name = os.path.splitext(os.path.basename(e["path"]))[0] + ".jsonl"
            write_atomic(os.path.join(oracle_dir, name), "".join(lines).encode("utf-8"))

    print(len(entries), "model files written")


if __name__ == "__main__":
    main()