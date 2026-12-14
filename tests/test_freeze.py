import os
from types import SimpleNamespace
import pytest
from corpus.fileio import recover_journal
from corpus.freeze import freeze_document, frozen_path


def make_row(name, size=99999):
    return SimpleNamespace(
        doc_location=f"/Archives/edgar/data/1/a/{name}",
        doc_type="EX-99.1", doc_size=size
    )


def make_fetch():
    calls = []

    def fetch(row):
        calls.append(row.doc_location)
        return b"<html>" + row.doc_location.encode() + b"</html>\n", 110, b"<script></script>"

    fetch.calls = calls
    return fetch


def setup(tmp_path):
    return str(tmp_path / "frozen"), str(tmp_path / "journal.jsonl")


def make_done(journal):
    return {(r["accession"], r["doc_name"]): r for r in recover_journal(journal)}


def run(row, acc, out, journal, done, fetch):
    return freeze_document(row, acc, "pair1", "train", "DDOG", out, journal, done, fetch=fetch)


def lines(journal):
    return open(journal, "rb").read().count(b"\n")


def test_fresh_two_documents(tmp_path):
    out, j = setup(tmp_path)
    fetch = make_fetch()
    r1 = run(make_row("a.htm"), "acc-1", out, j, {}, fetch)
    r2 = run(make_row("b.htm"), "acc-2", out, j, {}, fetch)
    assert r1['path'] != r2['path']
    assert open(r1['path'], 'rb').read() != open(r2['path'], 'rb').read()
    assert lines(j) == 2


def test_rerun_does_not_refetch(tmp_path):
    out, j = setup(tmp_path)
    fetch = make_fetch()
    row = make_row("a.htm")
    run(row, "acc-1", out, j, {}, fetch)
    run(row, "acc-1", out, j, make_done(j), fetch)
    assert len(fetch.calls) == 1


def test_unjournaled_file_is_refetched(tmp_path):
    out, j = setup(tmp_path)
    fetch = make_fetch()
    row = make_row("a.htm")
    os.makedirs(out)
    path = frozen_path(out, "DDOG", "acc-1", "EX-99.1")
    open(path, "wb").write(b"junk")
    run(row, "acc-1", out, j, {}, fetch)
    assert len(fetch.calls) == 1
    assert open(path, "rb").read() != b"junk"
    assert lines(j) == 1


def test_turn_journal_line_is_torn(tmp_path):
    out, j = setup(tmp_path)
    fetch = make_fetch()
    row = make_row("a.htm")
    run(row, "acc-1", out, j, {}, fetch)
    data = open(j, "rb").read()
    open(j, "wb").write(data[:-20])
    run(row, "acc-1", out, j, make_done(j), fetch)
    assert len(fetch.calls) == 2
    assert lines(j) == 1


def test_changed_byte_raises(tmp_path):
    out, j = setup(tmp_path)
    fetch = make_fetch()
    row = make_row("a.htm")
    rec = run(row, "acc-1", out, j, {}, fetch)
    data = open(rec["path"], "rb").read()
    bad = b"X" + data[1:]
    open(rec["path"], "wb").write(bad)
    with pytest.raises(ValueError):
        run(row, "acc-1", out, j, make_done(j), fetch)
    assert open(rec["path"], "rb").read() == bad
    assert len(fetch.calls) == 1


def test_size_is_stored_size(tmp_path):
    out, j = setup(tmp_path)
    fetch = make_fetch()
    row = make_row("a.htm")
    rec = run(row, "acc-1", out, j, {}, fetch)
    assert rec["size"] == len(open(rec["path"], "rb").read())
    run(row, "acc-1", out, j, make_done(j), fetch)
    assert len(fetch.calls) == 1


def test_missing_journaled_file_raises(tmp_path):
    out, j = setup(tmp_path)
    fetch = make_fetch()
    row = make_row("a.htm")
    rec = run(row, "acc-1", out, j, {}, fetch)
    os.remove(rec["path"])
    with pytest.raises(ValueError):
        run(row, "acc-1", out, j, make_done(j), fetch)