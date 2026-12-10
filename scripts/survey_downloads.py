from edgar_client import fetch_filing_index, parse_filing_index, fetch_document
from corpus.freeze import fetch_validated
from corpus.select_findings import DATA_DIR, select, make_index_getter
import time

stats = {}
for path in sorted(DATA_DIR.glob("*json")):
    cik = str(int(path.stem))
    index_of = make_index_getter(cik)
    selected = select(path, index_of)
    name = selected["name"]

    for fin, e in selected["kept"]:

        for filing in (fin, e):
            for row in index_of(filing).rows:
                if row.doc_type not in ("EX-99.1", "10-Q"):
                    continue
                s = stats.setdefault((name, row.doc_type),
                                     {"tried": 0, "passed": 0, "removed": set()})
                s["tried"] += 1

                try:
                    _, n, _ = fetch_validated(row)
                    s["passed"] += 1
                    s["removed"].add(n)

                except Exception as ex:
                    print("FAIL", filing.accession, row.doc_type, type(ex).__name__, ex)
                time.sleep(0.5)

for (name, dt), s in stats.items():
    print(name, dt, s["tried"], s["passed"], s["tried"] - s["passed"], sorted(s["removed"]))
