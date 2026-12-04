"""
edgar_client.py

Thin client for SEC EDGAR's public, keyless JSON endpoints.

Responsibilities:
    - Download and cache the full ticker -> CIK mapping (company_tickers.json)
      and resolve a ticker symbol to its 10-digit CIK (get_cik).
    - Download and cache a company's full filing history from the
      submissions API (get_submissions), given its CIK.

All requests set a SEC-compliant User-Agent (from USER_NAME / USER_EMAIL
in the environment) and are cached to disk on first fetch, so repeat
calls for the same ticker/CIK make no further network requests.
"""


import json
import os

import requests
from dotenv import load_dotenv
from pydantic import BaseModel
from bs4 import BeautifulSoup
from pathlib import Path

import re

load_dotenv()


class Filing(BaseModel):
    form: str
    filing_date: str      # ISO "YYYY-MM-DD"; string comparison is chronological
    report_date: str      # period end for 10-Q/10-K; event date for 8-K
    accession: str
    primary_doc: str
    items: frozenset      # 8-K item numbers, e.g. {"2.02", "9.01"}


class FilingIndexRow(BaseModel):
    doc_type: str
    doc_description: str
    doc_location: str
    doc_size: int | None = None


class FilingIndex(BaseModel):
    accession_number: str
    rows: list[FilingIndexRow]


CACHE_PATH = "company_tickers.json"

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"

METADATA_PATH = "company_metadata"

CIK_URL = "https://data.sec.gov/submissions"

SEC_ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data"

SEC_FILING_IDX_PATH = "filing_indexes"

SEC_FILING_IDX_DIR = Path('filing_indexes')

user_name = os.getenv("USER_NAME")
user_email = os.getenv("USER_EMAIL")
headers = {"User-Agent": f"{user_name} {user_email}"}

def _load_cache(PATH: str, file_type: str):
    with open(PATH, "r", encoding="utf-8") as f:
        if file_type == 'json':
            return json.load(f)
        else:
            return f.read()


def _fetch_and_cache(URL: str, PATH: str, file_type: str):
    response = requests.get(URL, headers=headers)

    if response.status_code != 200:
        raise RuntimeError(
            f"Failed to fetch {URL} — status {response.status_code}"
        )

    os.makedirs(os.path.dirname(PATH) or ".", exist_ok=True)
    tmp_path = PATH + ".tmp"

    if file_type == 'json':
        data = response.json()
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    else:
        data = response.text
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(data)

    os.replace(tmp_path, PATH)
    return data


def get_cik(company_ticker: str) -> str:
    company_ticker = company_ticker.upper()

    data = _load_cache(PATH=CACHE_PATH, file_type='json') if os.path.exists(CACHE_PATH) else _fetch_and_cache(URL=TICKERS_URL, PATH=CACHE_PATH, file_type='json')

    ticker_index = {company["ticker"]: company for company in data.values()}
    company_data = ticker_index.get(company_ticker)

    if company_data is None:
        raise LookupError(f"Ticker '{company_ticker}' not found in SEC ticker file")

    return str(company_data["cik_str"])


def get_submissions(company_ticker: str):

    cik_str = get_cik(company_ticker)

    n = len(cik_str)
    cik_str = "0"*(10-n) + cik_str
    company_metadata_path = f"{METADATA_PATH}/{cik_str}.json"
    CIK_REQ_URL = f"{CIK_URL}/CIK{cik_str}.json"

    data = _load_cache(PATH=company_metadata_path, file_type='json') if os.path.exists(company_metadata_path) else _fetch_and_cache(URL=CIK_REQ_URL, PATH=company_metadata_path, file_type='json')

    return data

def load_filings(company_ticker: str) -> list[Filing]:

    data = get_submissions(company_ticker)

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

    return filings


def fetch_filing_index(cik_unpadded: str, accession_with_dash: str):

    accession_without_dash = "".join(accession_with_dash.split('-'))
    FILING_HTML_PATH = f"{SEC_FILING_IDX_PATH}/{accession_with_dash}.html"
    SEC_ARCHIVE_REQ = f"{SEC_ARCHIVE_URL}/{cik_unpadded}/{accession_without_dash}/{accession_with_dash}-index.htm"

    filing_data = _load_cache(PATH=FILING_HTML_PATH, file_type='html') if os.path.exists(FILING_HTML_PATH) else _fetch_and_cache(URL=SEC_ARCHIVE_REQ, PATH=FILING_HTML_PATH, file_type='html')

    return filing_data


def parse_filing_index(html: str, accession_number: str) -> FilingIndex:

    soup = BeautifulSoup(html, "html.parser")
    filing_idx_rows = []

    for table in soup.find_all("table", class_="tableFile"):
        for tr in table.find_all("tr"):
            cells = tr.find_all("td")
            if len(cells) < 5:
                continue

            link = cells[2].find("a")
            if link is None:
                print(f"WARNING {accession_number}: row without link skipped")
                continue

            size_text = cells[4].get_text(strip=True)
            filing_idx_rows.append(
                FilingIndexRow(
                    doc_type=cells[3].get_text(strip=True),
                    doc_description=cells[1].get_text(strip=True),
                    doc_location=link["href"],
                    doc_size=int(size_text) if size_text else None,
                )
            )

    return FilingIndex(accession_number=accession_number, rows=filing_idx_rows)


'''
def byte_checker(idx_row, accession_with_dash):

    if idx_row.doc_type == "EX-99.1":

        LINK_EX991 = f"https://www.sec.gov{idx_row.doc_location}"
        provided_size = idx_row.doc_size

        path_test = f"test_bytes/{accession_with_dash}_ex991.html"

        ex991 = requests.get(
            url=LINK_EX991,
            headers=headers,
            timeout=30
        )
        ex991.raise_for_status()

        raw_content = ex991.content
        raw_size = len(raw_content)

        start_marker = b"<TEXT>"
        end_marker = b"</TEXT>"

        start = raw_content.find(start_marker)
        end = raw_content.rfind(end_marker)

        if start == -1 or end == -1 or end < start:
            raise ValueError(
                f"Could not identify <TEXT> boundaries for {accession_with_dash}"
            )

        html_bytes = raw_content[
            start + len(start_marker):end
        ]

        wrapper_bytes = (
            raw_content[:start + len(start_marker)]
            + raw_content[end:]
        )

        html_size = len(html_bytes)
        wrapper_size = len(wrapper_bytes)

        # Exact candidate tag observed in the previous investigation
        candidate_tag = (
            b'<script type="text/javascript"  '
            b'src="/InwFhQ46E/CkOtRJ2Kw/1i9bJVmfQz0mGwYQ/'
            b'Qk1QICE/Xk/plNCtHahI"></script>'
        )

        # Count all script openings in the extracted HTML
        script_count = html_bytes.lower().count(b"<script")

        # Count exact occurrences of the candidate tag
        candidate_count = html_bytes.count(candidate_tag)

        # Find candidate tag and inspect preceding bytes
        tag_position = html_bytes.find(candidate_tag)

        if tag_position != -1:
            preceding_40_bytes = html_bytes[
                max(0, tag_position - 40):tag_position
            ]
        else:
            preceding_40_bytes = None

        # Check whether the exact candidate tag occurs at the end,
        # immediately before </body>, allowing whitespace.
        terminal_pattern = re.compile(
            re.escape(candidate_tag) + rb"\s*</body>\s*</html>\s*$",
            re.IGNORECASE
        )

        terminal_match = bool(terminal_pattern.search(html_bytes))

        
        print("\n" + "=" * 75)
        print("ACCESSION:", accession_with_dash)
        print("=" * 75)

        print("HTTP Status:", ex991.status_code)
        print("Raw response size:", raw_size)
        print("Provided size:", provided_size)
        print("HTML document:", html_size, "bytes")
        print("Wrapper:", wrapper_size, "bytes")

        print("Raw - Provided:", raw_size - provided_size)
        print("Raw - HTML:", raw_size - html_size)
        print("Provided - HTML:", provided_size - html_size)
        

        print("\n--- Candidate Script Analysis ---")
        print("Candidate tag length:", len(candidate_tag))
        print("Total <script openings in HTML:", script_count)
        print("Exact candidate tag occurrences:", candidate_count)
        print("Candidate tag found:", tag_position != -1)
        print("Candidate tag at terminal position:", terminal_match)

        
        print("\n40 bytes before candidate tag:")
        print(repr(preceding_40_bytes))

        print("\nFirst 300 raw response bytes:")
        print(repr(raw_content[:300]))

        print("\nLast 300 raw response bytes:")
        print(repr(raw_content[-300:]))

        print("\nLast 300 HTML bytes:")
        print(repr(html_bytes[-300:]))

        # Save the extracted HTML for manual inspection
        with open(path_test, "wb") as file:
            file.write(html_bytes)

        print("\nSaved extracted HTML to:", path_test)
    
'''


TAG = re.compile(
    rb'<script type="text/javascript"\s+src="/[A-Za-z0-9/_-]+"></script>(?=\s*</body>)',
    re.IGNORECASE
)

def strip_injected_tag(raw):
    cleaned, n = TAG.subn(b"", raw)
    if n > 1:
        raise ValueError(f"found {n} injected tags")
    return cleaned, len(raw) - len(cleaned)


def check_size(cleaned, doc_size):
    if len(cleaned) != doc_size:
        raise ValueError(f"size {len(cleaned)} != index {doc_size}")


def extract_html(cleaned):
    start = cleaned.find(b"<TEXT>")
    end = cleaned.rfind(b"</TEXT>")
    if start == -1 or end < start:
        raise ValueError("no <TEXT> wrapper")
    return cleaned[start + len(b"<TEXT"):end]


if __name__ == "__main__":
    filings = load_filings(company_ticker="DDOG")
    cik = get_cik(company_ticker="DDOG")

    accessions = [
        f.accession for f in filings
        if f.form == "8-K" and "2.02" in f.items
    ]

    # print("Accessions:", accessions)

    for accession in accessions:
        html = fetch_filing_index(cik_unpadded=cik, accession_with_dash=accession)
        index = parse_filing_index(html, accession)
        print("Accession:",accession)
        for row in index.rows:
            print(row.doc_type)
            # byte_checker(idx_row=row, accession_with_dash=accession)
            if row.doc_type == "EX-99.1":
                LINK_EX991 = f"https://www.sec.gov{row.doc_location}"
                raw = requests.get(url=LINK_EX991, headers=headers, timeout=30).content
                cleaned, n = strip_injected_tag(raw)
                print(n, len(cleaned), row.doc_size)
                print()
