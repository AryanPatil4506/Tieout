from corpus.select_findings import DATA_DIR, select, make_index_getter
from edgar_client import fetch_filing_index, parse_filing_index, headers, strip_injected_tag
import requests

path = DATA_DIR / "0001404655.json"
cik = str(int(path.stem))
result = select(path, make_index_getter(cik))
pairs = result['kept']

for fin, eight_k in pairs:
    html = fetch_filing_index(cik, fin.accession)
    index = parse_filing_index(html, fin.accession)
    for row in index.rows:
        break
        # print(repr(row.doc_type), row.doc_location, row.doc_size)

    row = next(r for r in index.rows if r.doc_type == "10-Q")
    loc = row.doc_location
    if loc.startswith("/ix?doc="):
        loc = loc.split("doc=", 1)[1]
    url = f"https://www.sec.gov{loc}"

    raw = requests.get(url, headers=headers, timeout=30).content
    print(url, len(raw), row.doc_size, len(raw) - row.doc_size)
    # print(repr(raw[:200]))
    # print(repr(raw[-300:]))

    cleaned, n = strip_injected_tag(raw)
    print(n, len(cleaned) == row.doc_size)
