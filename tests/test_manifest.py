import pytest
from corpus.manifest import build_manifest


def rec(acc, name, **extra):
    r = {"accession": acc, "doc_name": name, "doc_type": "10-Q",
         "pair_id": "P1", "split": "train", "path": "frozen/x.html",
         "sha256": "ab", "size": 5, "fetched_at": "t1",
         "bytes_removed": 110, "removed_text": "<script>"}
    r.update(extra)
    return r


def test_exact_bytes():
    expected = (b'{"accession":"A-1","doc_name":"a.htm","doc_type":"10-Q",'
                b'"pair_id":"P1","path":"frozen/x.html","sha256":"ab",'
                b'"size":5,"split":"train"}\n')
    assert build_manifest([rec("A-1", "a.htm")]) == expected


def test_order_does_not_matter():
    a, b, c = rec("A-1", "a.htm"), rec("A-2", "a.htm"), rec("A-2", "b.htm")
    assert build_manifest([a, b, c]) == build_manifest([c, b, a])


def test_run_fields_do_not_matter():
    a = rec("A-1", "a.htm")
    b = rec("A-1", "a.htm", fetched_at="t2", bytes_removed=115, removed_text="<x>")
    assert build_manifest([a]) == build_manifest([b])


def test_duplicate_key_raises():
    with pytest.raises(ValueError):
        build_manifest([rec("A-1", "a.htm"), rec("A-1", "a.htm")])