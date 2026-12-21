import hashlib
import json
import os
from corpus.manifest import FIELDS


def parse_jsonl(data):
    return [json.loads(line) for line in data.splitlines()]


def verify(entries, journal_records, root, frozen_dir):
    problems = []
    journal = {(r["accession"], r["doc_name"]): r for r in journal_records}
    manifest_keys = set()
    manifest_paths = set()

    for e in entries:
        key = (e["accession"], e["doc_name"])
        manifest_keys.add(key)
        manifest_paths.add(e["path"])
        j = journal.get(key)

        if j is None:
            problems.append(f"no journal line: {key}")
        else:
            for f in FIELDS:
                if j[f] != e[f]:
                    problems.append(f"journal differs on {f}: {key}")

        full = os.path.join(root, e["path"])
        if not os.path.isfile(full):
            problems.append(f"missing file: {e['path']}")
            continue
        with open(full, "rb") as fh:
            data = fh.read()
        if len(data) != e["size"]:
            problems.append(f"size differs: {e['path']}")
        if hashlib.sha256(data).hexdigest() != e["sha256"]:
            problems.append(f"sha256 differs: {e['path']}")

    for key in journal:
        if key not in manifest_keys:
            problems.append(f"journal line not in manifest: {key}")

    for name in sorted(os.listdir(frozen_dir)):
        if name.endswith(".tmp"):
            continue
        full = os.path.join(frozen_dir, name)
        rel = os.path.relpath(full, root).replace(os.sep, "/")
        if rel not in manifest_paths:
            problems.append(f"file not in manifest: {rel}")
    return problems


def leakage(entries):
    problems = []
    pair_splits = {}
    hash_splits = {}

    for e in entries:
        pair_splits.setdefault(e["pair_id"], set()).add(e["split"])
        hash_splits.setdefault(e["sha256"], set()).add(e["split"])
    for pair_id, splits in pair_splits.items():
        if len(splits) > 1:
            problems.append(f"pair in both splits: {pair_id}")
    for h, splits in hash_splits.items():
        if len(splits) > 1:
            problems.append(f"same content in both splits: {h}")
    return problems