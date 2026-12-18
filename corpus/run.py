from collections import namedtuple
from pathlib import Path

from edgar_client import ensure_submissions
from corpus.config import EXPECTED_PAIRS, EXPECTED_SPLIT_DOCS
from corpus.fileio import recover_journal
from corpus.freeze import freeze_document, doc_name_of
from corpus.select_findings import select, make_index_getter
from corpus.split import split

Job = namedtuple("Job", "ticker row accession pair_id split")


def pick_row(index_of, filing, doc_type):
    rows = [r for r in index_of(filing).rows if r.doc_type == doc_type]
    if len(rows) != 1:
        raise ValueError(f"{filing.accession}: expected 1 {doc_type} row, found {len(rows)}")
    return rows[0]


def plan_jobs(ticker, pairs, split_type, index_of):
    jobs = []
    for fin, e in pairs:
        for filing, doc_type in ((fin, "10-Q"), (e, "EX-99.1")):
            row = pick_row(index_of, filing, doc_type)
            jobs.append(Job(ticker=ticker, row=row, accession=filing.accession, pair_id=fin.accession, split=split_type))
    return jobs


def plan_ticker(ticker, cutoff):
    metadata_path = ensure_submissions(company_ticker=ticker)
    index_of = make_index_getter(str(int(Path(metadata_path).stem)))
    kept = select(path=Path(metadata_path), index_of=index_of)["kept"]
    if len(kept) != EXPECTED_PAIRS[ticker]:
        raise ValueError(f"{ticker}: split lost, duplicated or shared pairs")

    train, held_out = split(pairs=kept, cutoff=cutoff)
    shared = {f.accession for f, _ in train} & {f.accession for f, _ in held_out}
    if len(train) + len(held_out) != len(kept) or shared:
        raise ValueError(f"{ticker}: split lost, duplicated or shared pairs")

    return (plan_jobs(ticker, train, "train", index_of)
            + plan_jobs(ticker, held_out, "eval", index_of))


def check_split_totals(jobs, tickers):
    if set(tickers) != set(EXPECTED_PAIRS):
        return
    counts = {s: sum(j.split == s for j in jobs) for s in ("train", "eval")}
    if counts != EXPECTED_SPLIT_DOCS:
        raise ValueError(f"split totals {counts}, expected {EXPECTED_SPLIT_DOCS}")


def freeze_jobs(jobs, done, fetch, out_dir, journal_path):
    records = []
    for job in jobs:
        record = freeze_document(
            row=job.row, accession=job.accession, pair_id=job.pair_id, split=job.split,
            label=job.ticker, out_dir=out_dir, journal_path=journal_path,
            done=done, fetch=fetch
        )

        done[(job.accession, record["doc_name"])] = record
        records.append(record)

    return records


def run(tickers, cutoff, out_dir, journal_path, fetch):
    jobs = []
    for ticker in tickers:
        jobs += plan_ticker(ticker, cutoff)

    check_split_totals(jobs, tickers)

    planned = {(j.accession, doc_name_of(j.row)) for j in jobs}

    done = {(r["accession"], r["doc_name"]): r
            for r in recover_journal(journal_path=journal_path)}

    stray = set(done) - planned
    
    if stray:
        raise ValueError(f"{len(stray)} journal entries are not in the plan: {sorted(stray)[:3]}")

    return jobs, freeze_jobs(jobs, done, fetch, out_dir, journal_path)