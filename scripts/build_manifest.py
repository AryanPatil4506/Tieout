import hashlib
import os
from corpus.config import PROJECT_ROOT, JOURNAL_PATH
from corpus.fileio import recover_journal, write_atomic
from corpus.manifest import build_manifest

MANIFEST_PATH = os.path.join(str(PROJECT_ROOT), "manifest.jsonl")


def main():
    first = build_manifest(recover_journal(JOURNAL_PATH))
    second = build_manifest(recover_journal(JOURNAL_PATH))
    if first != second:
        return SystemExit("two builds differ")
    
    write_atomic(path=MANIFEST_PATH, data=first)

    with open(MANIFEST_PATH, "rb") as f:
        data = f.read()
    print(len(data.splitlines()), "entries", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
