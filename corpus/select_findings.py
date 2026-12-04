"""
select_filings.py — corpus selection for Tieout (corpus-freeze phase).

Pairing logic over the cached submissions JSON written by
edgar_client.get_submissions(). Network access happens only through the
index_of function passed in (see make_index_getter).

Pairing rule (per financial filing, not per 8-K):
    period_end  <  earnings 8-K filing date  <=  10-Q/10-K filing date
Only 8-Ks whose filing lists an EX-99.1 are candidates.
If several candidates fall inside that window, the LATEST one wins.

Outcome per pair:
    8-K + 10-Q  -> kept (regular quarter)
    8-K + 10-K  -> Q4 release, dropped for v1
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from edgar_client import FilingIndex, fetch_filing_index, parse_filing_index

DATA_DIR = Path(__file__).resolve().parent.parent / "company_metadata"
START_DATE = "2023-06-01"            # earliest 10-Q/10-K filing date considered
FINANCIAL_FORMS = {"10-Q", "10-K"}   # exact match -> amendments (10-Q/A, 10-K/A) excluded
LOG_PATH = Path(__file__).resolve().parent / "no_ex991.log"


@dataclass(frozen=True)
class Filing:
    form: str
    filing_date: str      # ISO "YYYY-MM-DD"; string comparison is chronological
    report_date: str      # period end for 10-Q/10-K; event date for 8-K
    accession: str
    primary_doc: str
    items: frozenset      # 8-K item numbers, e.g. {"2.02", "9.01"}



# Loading

def load_filings(path: Path) -> tuple[str, list[Filing]]:
    """Turn the columnar `filings.recent` arrays into one Filing per row."""
    data = json.loads(path.read_text(encoding="utf-8"))
    recent = data["filings"]["recent"]
    n = len(recent["form"])
    items_col = recent.get("items", [""] * n)

    filings = [
        Filing(
            form=recent["form"][i],
            filing_date=recent["filingDate"][i],
            report_date=recent["reportDate"][i],
            accession=recent["accessionNumber"][i],
            primary_doc=recent["primaryDocument"][i],
            items=frozenset(s.strip() for s in items_col[i].split(",") if s.strip()),
        )
        for i in range(n)
    ]
    return data.get("name", path.stem), filings


# Filters

def earnings_8ks(filings: list[Filing]) -> list[Filing]:
    """All 8-Ks declaring Item 2.02. No date filter: the pairing window does that."""
    return sorted(
        (f for f in filings if f.form == "8-K" and "2.02" in f.items),
        key=lambda f: f.filing_date,
    )


def financial_filings(filings: list[Filing], start: str = START_DATE) -> list[Filing]:
    """Original 10-Qs and 10-Ks filed on/after `start` that have a period end."""
    return sorted(
        (f for f in filings
         if f.form in FINANCIAL_FORMS and f.filing_date >= start and f.report_date),
        key=lambda f: f.filing_date,
    )


# Pairing

def has_ex_991(index: FilingIndex) -> bool:
    return any(row.doc_type == "EX-99.1" for row in index.rows)


def make_index_getter(cik: str) -> Callable:
    def index_of(e: Filing) -> FilingIndex:
        html = fetch_filing_index(cik, e.accession)
        return parse_filing_index(html, e.accession)
    return index_of


def log_line(name: str, e: Filing, index: FilingIndex) -> str:
    rows = [(r.doc_type, r.doc_size) for r in index.rows]
    return f"{name} | {e.accession} | {e.filing_date} | {','.join(sorted(e.items))} | {rows}"


def pair_by_period(financials, eight_ks, index_of, start: str = START_DATE):
    pairs: list[tuple[Filing, Filing]] = []
    no_exhibit: list[tuple[Filing, FilingIndex]] = []
    unmatched_financials: list[Filing] = []

    for fin in financials:
        window = [e for e in eight_ks
                  if fin.report_date < e.filing_date <= fin.filing_date]

        candidates = []
        for e in window:
            index = index_of(e)
            if has_ex_991(index):
                candidates.append(e)
            else:
                no_exhibit.append((e, index))

        if candidates:
            pairs.append((fin, max(candidates, key=lambda e: e.filing_date)))
        else:
            unmatched_financials.append(fin)

    used = [e.accession for _, e in pairs]
    assert len(used) == len(set(used)), "an 8-K was paired with two financial filings"

    skipped = {e.accession for e, _ in no_exhibit}
    matched = set(used)
    unmatched_8ks = [e for e in eight_ks
                     if e.accession not in (matched | skipped) and e.filing_date >= start]

    return pairs, unmatched_8ks, unmatched_financials, no_exhibit


def select(path: Path, index_of) -> dict:
    name, filings = load_filings(path)
    pairs, unmatched_8ks, unmatched_fin, no_exhibit = pair_by_period(
        financial_filings(filings), earnings_8ks(filings), index_of
    )
    return {
        "name": name,
        "kept": [(f, e) for f, e in pairs if f.form == "10-Q"],
        "q4_dropped": [(f, e) for f, e in pairs if f.form == "10-K"],
        "unmatched_8ks": unmatched_8ks,
        "unmatched_financials": unmatched_fin,
        "no_exhibit": no_exhibit,
    }



# Report

def main() -> None:
    log_lines = []
    for path in sorted(DATA_DIR.glob("*.json")):
        index_of = make_index_getter(str(int(path.stem)))
        r = select(path, index_of)
        print(f"\n{'=' * 70}\n{r['name']}  ({path.name})\n{'=' * 70}")
        print(f"kept={len(r['kept'])}  q4_dropped={len(r['q4_dropped'])}  "
              f"unmatched_8ks={len(r['unmatched_8ks'])}  "
              f"unmatched_financials={len(r['unmatched_financials'])}  "
              f"no_exhibit={len(r['no_exhibit'])}")

        for fin, e in r["kept"] + r["q4_dropped"]:
            tag = "KEEP" if fin.form == "10-Q" else "Q4  "
            print(f"  {tag} period={fin.report_date}  8-K {e.filing_date} "
                  f"-> {fin.form} {fin.filing_date}")
        for e in r["unmatched_8ks"]:
            print(f"  UNMATCHED 8-K  {e.filing_date}  items={','.join(sorted(e.items))}")
        for fin in r["unmatched_financials"]:
            print(f"  UNMATCHED {fin.form}  period={fin.report_date}  filed={fin.filing_date}")
        for e, index in r["no_exhibit"]:
            line = log_line(r["name"], e, index)
            print(f"  NO EX-99.1  {line}")
            log_lines.append(line)

    LOG_PATH.write_text("\n".join(log_lines), encoding="utf-8")


if __name__ == "__main__":
    main()

    # empty index smoke test
    
    # fake = lambda e: FilingIndex(accession_number=e.accession, rows=[])
    # r = select(DATA_DIR / "0001404655.json", fake)   # HubSpot
    # print({k: len(v) for k, v in r.items() if k != "name"})

