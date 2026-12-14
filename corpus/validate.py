import re

TAG = re.compile(
    rb'<script type="text/javascript"\s+src="/[A-Za-z0-9/_-]+"></script>(?=\s*</body>)',
    re.IGNORECASE
)
TEXT_OPEN = b"<TEXT>"
TEXT_CLOSE = b"</TEXT>"

class ShortDownload(Exception):
    pass


class ValidationError(Exception):
    pass


def strip_injected_tag(raw, doc_size):
    if len(raw) < doc_size:
        raise ShortDownload(f"{len(raw)} < {doc_size}")
    if len(raw) == doc_size:
        return raw, b""
    match = TAG.search(raw)
    if match is None:
        raise ValidationError("longer than index size, no known tag found")
    return TAG.sub(b"", raw, count=1), match.group(0)


def validate_download(raw, doc_type, doc_size):
    cleaned, removed = strip_injected_tag(raw, doc_size)

    if len(cleaned) < doc_size:
        raise ShortDownload(f"Possible corruption after stripping:{len(cleaned)} < {doc_size}")
    if len(cleaned) > doc_size:
        raise ValidationError(f"{len(cleaned)} > {doc_size} after stripping")

    if doc_type == "EX-99.1":
        start = cleaned.find(TEXT_OPEN)
        end = cleaned.rfind(TEXT_CLOSE)

        if start == -1 or end < start:
            raise ValidationError("EX-99.1 has no <TEXT> wrapper")
        
        content = cleaned[start + len(TEXT_OPEN):end]

    elif doc_type == "10-Q":
        if cleaned.lstrip().startswith(b"<DOCUMENT>"):
            raise ValidationError("10-Q unexpectedly has a wrapper")
        
        content = cleaned

    else:
        raise ValidationError(f"Unexpected doc type {doc_type}")

    # print(b"<TEXT>" in raw, b"<TEXT>" in content)
    # print(len(raw), len(content), doc_size)
    # print(content[:20])
    # print(content[-20:])
    # print(raw[:150], raw[-150:])

    return content, len(raw) - len(cleaned), removed

