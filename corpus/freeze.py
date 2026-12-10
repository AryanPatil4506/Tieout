import time
from edgar_client import fetch_document, FilingIndexRow
from corpus.validate import validate_download, ShortDownload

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