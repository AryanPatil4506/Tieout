import re
import os
from lxml import etree
import json
from corpus.config import PROJECT_ROOT


IX_NS = "http://www.xbrl.org/2013/inlineXBRL"

FORBIDDEN = ("<ix:", "</ix:", "xmlns:", "us-gaap", "xbrli", "dei:",
             "contextRef", "unitRef", "-sec-ix-hidden")

HIDDEN_STYLE = re.compile(r"-sec-ix-hidden\s*:\s*[^;]*;?")


def parse_xhtml(data):
    return etree.fromstring(data, etree.XMLParser(recover=False))


def visible_text(root):
    return "".join(root.itertext())


def strip_ixbrl(root):
    etree.strip_elements(root, f"{{{IX_NS}}}header", with_tail=False)
    before = visible_text(root)
    etree.strip_tags(root, f"{{{IX_NS}}}*")

    for el in root.iter(etree.Element):
        style = el.get("style")
        if style and "-sec-ix-hidden" in style:
            el.set("style", HIDDEN_STYLE.sub("", style))

    etree.cleanup_namespaces(root)

    if visible_text(root) != before:
        raise ValueError("strip changed the visible text")
    
    return etree.tostring(root, encoding="UTF-8", xml_declaration=True)


def assert_clean(data):
    for pattern in FORBIDDEN:
        at = data.find(pattern.encode())
        if at != -1:
            context = data[max(0, at - 60):at + 60]
            raise ValueError(f"XBRL residue {pattern!r}: {context!r}")


def model_view(data, doc_type):
    if doc_type == "10-Q":
        data = strip_ixbrl(parse_xhtml(data))
    elif doc_type != "EX-99.1":
        raise ValueError(f"unknown doc_type: {doc_type}")
    assert_clean(data)
    return data
