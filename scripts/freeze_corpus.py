import sys
import time
from collections import Counter

from corpus.config import CUTOFF, EXPECTED_PAIRS, JOURNAL_PATH, OUT_DIR
from corpus.freeze import fetch_validated
from corpus.run import run

calls = []


def counted_fetch(row):
    calls.append(row.doc_location)
    result = fetch_validated(row)
    time.sleep(0.5)
    return result


if __name__ == "__main__":
    tickers = sys.argv[1:] or list(EXPECTED_PAIRS)
    jobs, records = run(tickers, CUTOFF, str(OUT_DIR), JOURNAL_PATH, counted_fetch)
    counts = Counter((j.ticker, j.split) for j in jobs)
    for t in tickers:
        print(f"{t}: {counts[(t, 'train')]} train docs, {counts[(t, 'eval')]} eval docs")
    print(f"Total: {len(records)} documents, SEC fetches: {len(calls)}")