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


if __name__ == "__main__":
    MANIFEST_PATH = os.path.join(str(PROJECT_ROOT), "manifest.jsonl")

    with open(MANIFEST_PATH, "rb") as f:
        data = f.read()

    manifest_lines = data.splitlines()
    n = len(manifest_lines)
    res = {'pass': 0, 'fail': 0}

    for m in manifest_lines:
        try:
            manifest = json.loads(m.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ValueError("Invalid manifest record") from e

        manifest_path = os.path.join(str(PROJECT_ROOT), manifest["path"])
        manifest_doc_type = manifest["doc_type"]

        with open(manifest_path, "rb") as f:
            data = f.read()

        try:
            prep_data = model_view(data=data, doc_type=manifest_doc_type)
            res['pass'] += 1
        except Exception as e:
            res['fail'] += 1

    print("Total Manifest Files:", n)
    print("PASSED:", res['pass'])
    print("FAILED:", res['fail'])
        
