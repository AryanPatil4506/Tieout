import hashlib
from corpus.verify import verify, leakage

NAME = "frozen/X_A-1_10-Q.html"


def make(tmp_path, content=b"hello"):
    frozen = tmp_path / "frozen"
    frozen.mkdir(exist_ok=True)
    (frozen / "X_A-1_10-Q.html").write_bytes(content)
    return {"accession": "A-1", "doc_name": "a.htm", "doc_type": "10-Q",
            "pair_id": "P1", "split": "train", "path": NAME,
            "sha256": hashlib.sha256(content).hexdigest(), "size": len(content)}


def run(tmp_path, rec, journal=None):
    journal = [rec] if journal is None else journal
    return verify([rec], journal, str(tmp_path), str(tmp_path / "frozen"))


def test_clean(tmp_path):
    assert run(tmp_path, make(tmp_path)) == []


def test_corrupted_bytes(tmp_path):
    rec = make(tmp_path)
    (tmp_path / NAME).write_bytes(b"hellp")
    assert run(tmp_path, rec) == [f"sha256 differs: {NAME}"]


def test_missing_file(tmp_path):
    rec = make(tmp_path)
    (tmp_path / NAME).unlink()
    assert run(tmp_path, rec) == [f"missing file: {NAME}"]


def test_orphan_file(tmp_path):
    rec = make(tmp_path)
    (tmp_path / "frozen" / "Y_B-2_10-Q.html").write_bytes(b"x")
    assert run(tmp_path, rec) == ["file not in manifest: frozen/Y_B-2_10-Q.html"]


def test_tmp_file_ignored(tmp_path):
    rec = make(tmp_path)
    (tmp_path / "frozen" / "Z_C-3_10-Q.html.tmp").write_bytes(b"x")
    assert run(tmp_path, rec) == []


def test_no_journal_line(tmp_path):
    rec = make(tmp_path)
    assert run(tmp_path, rec, journal=[]) == ["no journal line: ('A-1', 'a.htm')"]


def test_journal_differs(tmp_path):
    rec = make(tmp_path)
    bad = dict(rec, sha256="zz")
    assert run(tmp_path, rec, journal=[bad]) == ["journal differs on sha256: ('A-1', 'a.htm')"]


def e(pair, split, sha, acc):
    return {"accession": acc, "doc_name": "a.htm", "pair_id": pair,
            "split": split, "sha256": sha}


def test_pair_in_both_splits():
    es = [e("P1", "train", "h1", "A-1"), e("P1", "eval", "h2", "A-2")]
    assert leakage(es) == ["pair in both splits: P1"]


def test_same_content_in_both_splits():
    es = [e("P1", "train", "h1", "A-1"), e("P2", "eval", "h1", "A-2")]
    assert leakage(es) == ["same content in both splits: h1"]


def test_no_leakage():
    es = [e("P1", "train", "h1", "A-1"), e("P2", "eval", "h2", "A-2")]
    assert leakage(es) == []