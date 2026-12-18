from types import SimpleNamespace

import pytest

from corpus import run as r
from corpus.fileio import append_journal


def make_row(name, doc_type="EX-99.1"):
    return SimpleNamespace(
        doc_location=f"/Archives/edgar/data/1/a/{name}", doc_type=doc_type, doc_size=1000
    )


def fake_fetch(row):
    return b"\n<html>" + row.doc_location.encode() + b"</html>\n", 115, b"<script></script>"


def job(t, n):
    return r.Job(t, make_row(f"{n}.htm"), f"acc-{n}", f"p-{n}", "train")


def test_freeze_jobs_returns_one_record_per_job(tmp_path):
    jobs = [job("DDOG", n) for n in "abc"]
    done = {}
    records = r.freeze_jobs(jobs, done, fake_fetch, str(tmp_path / "frozen"), str(tmp_path / "j.jsonl"))
    assert [x["accession"] for x in records] == ["acc-a", "acc-b", "acc-c"]
    assert len(done) == 3


def test_plan_failure_writes_nothing(tmp_path, monkeypatch):
    def fake_plan(ticker, cutoff):
        if ticker == "BBB":
            raise ValueError("hole")
        return [job("AAA", "a")]

    monkeypatch.setattr(r, "plan_ticker", fake_plan)
    out, journal = tmp_path / "frozen", tmp_path / "j.jsonl"
    with pytest.raises(ValueError):
        r.run(["AAA", "BBB"], "2025-03-31", str(out), str(journal), fake_fetch)
    assert not out.exists() and not journal.exists()


def test_stray_journal_line_stops_before_writing(tmp_path, monkeypatch):
    monkeypatch.setattr(r, "plan_ticker", lambda t, c: [job("AAA", "a")])
    journal = tmp_path / "j.jsonl"
    append_journal(journal_path=str(journal), record={"accession": "stray", "doc_name": "x.htm"})
    out = tmp_path / "frozen"
    with pytest.raises(ValueError):
        r.run(["AAA"], "2025-03-31", str(out), str(journal), fake_fetch)
    assert not out.exists()