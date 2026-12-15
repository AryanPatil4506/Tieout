from corpus.freeze import fetch_validated
from corpus.select_findings import DATA_DIR, select, make_index_getter
import time

def documents(result, index_of):
    items = []
    for f, e in result['kept']:
        for filing, doc_type in ((f, "10-Q"), (e, "EX-99.1")):
            matches = [r for r in index_of(filing).rows if r.doc_type == doc_type]
            assert len(matches) == 1, (filing.accession, doc_type, len(matches))
            items.append((filing.accession, matches[0]))
    return items

stats = {}
for path in sorted(DATA_DIR.glob("*json")):
    cik = str(int(path.stem))
    index_of = make_index_getter(cik)
    selected = select(path, index_of)
    name = selected["name"]

    # items = documents(selected, index_of)
    # name_ = lambda r: r.doc_location.rsplit("/", 1)[-1]
    # print(len(items), len({(a, r.doc_type) for a, r in items}), len({(a, name_(r)) for a, r in items}))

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
    