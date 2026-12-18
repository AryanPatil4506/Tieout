import time
from edgar_client import fetch_document, FilingIndexRow
from corpus.validate import validate_download, ShortDownload
from corpus.fileio import write_atomic, append_journal
import os
import hashlib
from datetime import datetime, timezone


def fetch_validated(row: FilingIndexRow):
    url = f"https://www.sec.gov{row.doc_location}"

    for attempt in range(3):
        raw = fetch_document(url)
        try:
            return validate_download(raw=raw, doc_type=row.doc_type, doc_size=row.doc_size)
        except ShortDownload:
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))


def frozen_path(out_dir, label, accession, doc_type):
    return os.path.join(out_dir, f"{label}_{accession}_{doc_type}.html")


def doc_name_of(row):
    return row.doc_location.rsplit("/", 1)[-1]


def freeze_document(row, accession, pair_id, split, label, out_dir: str, journal_path, done, fetch=fetch_validated):
    doc_name = doc_name_of(row)
    key = (accession, doc_name)
    path = frozen_path(out_dir, label, accession, row.doc_type)

    if not label or not all(c.isalnum() or c in ".-" for c in label):
        raise ValueError("Invalid label")

    record = done.get(key)
    if record is not None:
        if not os.path.exists(path):
            raise ValueError(f"Joutnaled file missing: {path}")
        with open(path, "rb") as f:
            data_html = f.read()

        if len(data_html) != record['size']:
            raise ValueError(f"Size mismatch for {path}")
        if hashlib.sha256(data_html).hexdigest() != record["sha256"]:
            raise ValueError(f"Hash mismatch for {path}")
        if record["split"] != split or record["pair_id"] != pair_id:
            raise ValueError(f"Journaled record disagrees with current inputs for {path}")
        return record
    
    content, bytes_removed, removed_bytes = fetch(row)
    relative_path = f"{os.path.basename(os.path.normpath(out_dir))}/{os.path.basename(path)}"
    record = {
        "accession": accession,
        "doc_name": doc_name,
        "doc_type": row.doc_type,
        "pair_id": pair_id,
        "split": split,
        "path": relative_path,
        "sha256": hashlib.sha256(content).hexdigest(),
        "size": len(content),
        "bytes_removed": bytes_removed,
        "removed_text": removed_bytes.decode("utf-8", errors="replace"),
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    os.makedirs(out_dir, exist_ok=True)
    write_atomic(path=path, data=content)
    append_journal(journal_path=journal_path, record=record)
    return record
