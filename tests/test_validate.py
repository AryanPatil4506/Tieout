import pytest
from corpus.validate import validate_download, ValidationError, ShortDownload

HTML = b"<html><body><p>hi</p></body></html>\n"
WRAP = b"<DOCUMENT>\n<TYPE>EX-99.1\n<TEXT>\n" + HTML + b"</TEXT>\n</DOCUMENT>\n"
TAG = b'<script type="text/javascript"  src="/aB1/cD2"></script>'


def with_tag(doc, n=1, tag=TAG):
    return doc.replace(b"</body>", tag * n + b"</body>")


def test_ex991_ok():
    content, n, removed = validate_download(with_tag(WRAP), "EX-99.1", len(WRAP))
    assert content == b"\n" + HTML
    assert n == len(TAG) and removed == TAG


def test_two_tags_stop():
    with pytest.raises(ValidationError):
        validate_download(with_tag(WRAP, n=2), "EX-99.1", len(WRAP))


def test_short_download_retries():
    with pytest.raises(ShortDownload):
        validate_download(with_tag(WRAP)[:-20], "EX-99.1", len(WRAP))


def test_unmatched_tag_stops():
    odd = b'<script type="text/javascript"  src="/a.b"></script>'
    with pytest.raises(ValidationError):
        validate_download(with_tag(WRAP, tag=odd), "EX-99.1", len(WRAP))


def test_10q_with_wrapper_stops():
    with pytest.raises(ValidationError):
        validate_download(with_tag(WRAP), "10-Q", len(WRAP))