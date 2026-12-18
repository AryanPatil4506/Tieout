import pytest
from corpus.validate import validate_download, ValidationError, ShortDownload

HTML = b"<html><body><p>hi</p></body></html>\n"
WRAP = b"<DOCUMENT>\n<TYPE>EX-99.1\n<TEXT>\n" + HTML + b"</TEXT>\n</DOCUMENT>\n"
TAG = b'<script type="text/javascript"  src="/aB1/cD2"></script>'

raw = (
    b"<DOCUMENT>\n"
    b"<TYPE>EX-99.1\n"
    b"<SEQUENCE>2\n"
    b"<FILENAME>sample_ex99.htm\n"
    b"<DESCRIPTION>EXHIBIT 99.1\n"
    b"<TEXT>\n"
    b"<html>\n"
    b"<head><title>Sample Filing</title></head>\n"
    b"<body>\n"
    b"<h1>Quarterly Results</h1>\n"
    b"<p>Revenue increased by 12%.</p>\n"
    b"""<script type="text/javascript" src="/injected_js"></script>"""
    b"</body>\n"
    b"</html>\n"
    b"</TEXT>\n"
    b"</DOCUMENT>\n"
)

expected_content = (
    b"\n"
    b"<html>\n"
    b"<head><title>Sample Filing</title></head>\n"
    b"<body>\n"
    b"<h1>Quarterly Results</h1>\n"
    b"<p>Revenue increased by 12%.</p>\n"
    b"</body>\n"
    b"</html>\n"
)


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


def test_extract_text_content_and_doc_size():

    tag = b"""<script type="text/javascript" src="/injected_js"></script>"""

    content, bytes_removed, removed_bytes = validate_download(
        raw=raw,
        doc_type="EX-99.1",
        doc_size=len(raw) - len(tag)
    )

    assert content == expected_content
    assert bytes_removed == len(tag)
    assert removed_bytes == tag


def test_extraction_start_shifted_one_byte(monkeypatch):
    import corpus.validate as validator

    original = validator.validate_download

    def shifted_start(*args, **kwargs):
        content, bytes_removed, removed_bytes = original(*args, **kwargs)
        return content[1:], bytes_removed, removed_bytes

    monkeypatch.setattr(validator, "validate_download", shifted_start)

    with pytest.raises(AssertionError):
        content, _, _ = validator.validate_download(
            raw=raw,
            doc_type="EX-99.1",
            doc_size=len(raw) - len(
                b'<script type="text/javascript" src="/injected_js"></script>'
            )
        )
        assert content == expected_content


def test_extraction_end_shifted_one_byte(monkeypatch):
    import corpus.validate as validator

    original = validator.validate_download

    def shifted_end(*args, **kwargs):
        content, bytes_removed, removed_bytes = original(*args, **kwargs)
        return content[:-1], bytes_removed, removed_bytes

    monkeypatch.setattr(validator, "validate_download", shifted_end)

    with pytest.raises(AssertionError):
        content, _, _ = validator.validate_download(
            raw=raw,
            doc_type="EX-99.1",
            doc_size=len(raw) - len(
                b'<script type="text/javascript" src="/injected_js"></script>'
            )
        )
        assert content == expected_content