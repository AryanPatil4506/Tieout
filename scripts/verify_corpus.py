import os
from collections import Counter
from corpus.config import PROJECT_ROOT, OUT_DIR
from corpus.verify import parse_jsonl, verify, leakage


def read(name):
    with open(os.path.join(str(PROJECT_ROOT), name), "rb") as f:
        return parse_jsonl(f.read())


def main():
    entries = read("manifest.jsonl")
    journal = read("journal.jsonl")
    problems = verify(entries, journal, str(PROJECT_ROOT), str(OUT_DIR))
    problems += leakage(entries)
    counts = dict(Counter(e["split"] for e in entries))
    print(len(entries), "entries", counts)

    if len(entries) != 122 or counts != {"train": 66, "eval": 56}:
        problems.append("entry counts differ from 122 / 66 train / 56 eval")

    for p in problems:
        print(p)

    if problems:
        raise SystemExit(1)

    print("VERIFY OK")


if __name__ == "__main__":
    main()