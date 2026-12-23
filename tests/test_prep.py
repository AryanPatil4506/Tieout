import pytest
from corpus import prep

DOC = (b'<?xml version="1.0" encoding="utf-8"?>'
       b'<html xmlns="http://www.w3.org/1999/xhtml" '
       b'xmlns:ix="http://www.xbrl.org/2013/inlineXBRL" '
       b'xmlns:us-gaap="http://fasb.org/us-gaap/2024"><body>'
       b'<div style="display:none"><ix:header>hidden</ix:header></div>'
       b'<p>Loss (<ix:nonFraction name="us-gaap:NetIncomeLoss" contextRef="c1" '
       b'unitRef="usd">12,400</ix:nonFraction>). See Appendix: A</p>'
       b'<ix:nonNumeric name="us-gaap:PolicyTextBlock" contextRef="c1">'
       b'<p>We recognize revenue ratably.</p></ix:nonNumeric>'
       b'<span style="-sec-ix-hidden:f1;color:red">x</span>'
       b'</body></html>')

PATTERNS = ["<ix:", "</ix:", "xmlns:", "us-gaap", "xbrli", "dei:",
            "contextRef", "unitRef", "-sec-ix-hidden"]


def test_clean_document_passes():
    out = prep.model_view(DOC, "10-Q")
    root = prep.parse_xhtml(out)
    assert prep.visible_text(root) == (
        "Loss (12,400). See Appendix: AWe recognize revenue ratably.x"
    )
    assert b"color:red" in out


@pytest.mark.parametrize("pattern", PATTERNS)
def test_each_pattern_is_caught(pattern):
    with pytest.raises(ValueError) as error:
        prep.assert_clean(b"<p>" + pattern.encode() + b"</p>")
    assert repr(pattern) in str(error.value)


def test_deleting_strip_is_caught(monkeypatch):
    def bad_strip(root, tag):
        prep.etree.strip_elements(root, tag, with_tail=False)

    monkeypatch.setattr(prep.etree, "strip_tags", bad_strip)
    with pytest.raises(ValueError, match="visible text"):
        prep.model_view(DOC, "10-Q")


def test_press_release_is_unchanged():
    data = b"\n<html><body>Appendix: A </body></html>\n"
    assert prep.model_view(data, "EX-99.1") == data


def test_tagged_press_release_fails():
    with pytest.raises(ValueError, match="residue"):
        prep.model_view(b"<html><ix:x/></html>", "EX-99.1")


def test_unknown_doc_type_fails():
    with pytest.raises(ValueError, match="unknown doc_type"):
        prep.model_view(b"<html/>", "8-K")