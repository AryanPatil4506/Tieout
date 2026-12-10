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
import time

import requests
from dotenv import load_dotenv
from pydantic import BaseModel
from bs4 import BeautifulSoup
from pathlib import Path

from corpus.validate import strip_injected_tag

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


def _get_with_retries(URL: str, attempts=5):
    status = None
    for attempt in range(attempts):
        wait = 2 * (attempt + 1)
        try:
            response = requests.get(url=URL, headers=headers, timeout=30)
        except requests.RequestException:
            status = "network error"
        else:
            status = response.status_code
            if status == 200:
                return response
            retry_after = response.headers.get("Retry-After")
            if status in (403, 429) and retry_after and retry_after.isdigit():
                wait = int(retry_after)
            elif status < 500:
                break
        if attempt < attempts - 1:
            time.sleep(wait)
    raise RuntimeError(f"Failed to fetch {URL}: {status}")


def _fetch_and_cache(URL: str, PATH: str, file_type: str):
    response = _get_with_retries(URL=URL)
    os.makedirs(os.path.dirname(PATH) or ".", exist_ok=True)
    tmp_path = PATH + ".tmp"

    if file_type == 'json':
        data = response.json()
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    else:
        data = response.content
        with open(tmp_path, "wb") as f:
            f.write(data)

    os.replace(tmp_path, PATH)
    return data


def fetch_document(URL: str):
    return _get_with_retries(URL=URL).content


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
            else:
                if link["href"].startswith("/ix?doc="):
                    loc = link["href"].split("doc=", 1)[1]
                else:
                    loc = link["href"]

            size_text = cells[4].get_text(strip=True)
            filing_idx_rows.append(
                FilingIndexRow(
                    doc_type=cells[3].get_text(strip=True),
                    doc_description=cells[1].get_text(strip=True),
                    doc_location=loc,
                    doc_size=int(size_text) if size_text else None,
                )
            )

    return FilingIndex(accession_number=accession_number, rows=filing_idx_rows)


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
            # print(row.doc_type)
            # byte_checker(idx_row=row, accession_with_dash=accession)
            if row.doc_type == "EX-99.1":
                print(row.doc_type, row.doc_size, row.doc_location)
                LINK_EX991 = f"https://www.sec.gov{row.doc_location}"
                raw = requests.get(url=LINK_EX991, headers=headers, timeout=30).content
                cleaned, n = strip_injected_tag(raw)
                print(n, len(cleaned), row.doc_size)
                print()
