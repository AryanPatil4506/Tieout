import os
import json

def write_atomic(path: str, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp_path = path + ".tmp"

    with open(tmp_path, "wb") as f:
        f.write(data)

    os.replace(tmp_path, path)


def append_journal(journal_path: str, record):
    os.makedirs(os.path.dirname(journal_path) or ".", exist_ok=True)
    journal_line = (
        json.dumps(record, sort_keys=True) + "\n"
    ).encode("utf-8")

    with open(journal_path, "ab") as f:
        f.write(journal_line)


def recover_journal(journal_path: str):
    if not os.path.exists(journal_path):
        return []

    with open(journal_path, "rb") as f:
        journal_bytes = f.read()

    records = []

    end = journal_bytes.rfind(b"\n") + 1
    lines_complete = journal_bytes[:end].splitlines()

    for line in lines_complete:
        if not line:
            raise ValueError("Unexpected empty line in journal")

        try:
            record = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ValueError("Invalid journal record") from e
        
        records.append(record)

    if end < len(journal_bytes):
        with open(journal_path, "r+b") as f:
            f.truncate(end)

    return records