import json

FIELDS = ("accession", "doc_name", "doc_type", "pair_id",
          "split", "path", "sha256", "size")


def build_manifest(records):
    entries = {}
    for r in records:
        key = (r["accession"], r["doc_name"])
        if key in entries:
            raise ValueError(f"Duplicate key: {key}")
        entries[key] = {f: r[f] for f in FIELDS}
    lines = []
    for key in sorted(entries):
        line = json.dumps(entries[key], sort_keys=True, separators=(",", ":"))
        lines.append(line + "\n")
    return "".join(lines).encode("utf-8")