import re
from decimal import Decimal
from itertools import combinations

IX = "{http://www.xbrl.org/2013/inlineXBRL}"
XBRLI = "{http://www.xbrl.org/2003/instance}"
XBRLDI = "{http://xbrl.org/2006/xbrldi}"
NIL = "{http://www.w3.org/2001/XMLSchema-instance}nil"

PLAIN_NUMBER = re.compile(r"\d+(\.\d+)?|\.\d+")
SMALL = ("zero one two three four five six seven eight nine ten eleven twelve "
         "thirteen fourteen fifteen sixteen seventeen eighteen nineteen").split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
WORDS = {word:n for n, word in enumerate(SMALL)}
WORDS.update({word: n * 10 for n, word in enumerate(TENS, start=2)})
WORDS.update({"no": 0, "none": 0})
BIG = {"thousand": 1_000, "million": 1_00_000, "billion": 1_000_000_000}


def contexts(root):
    found = {}
    for ctx in root.iter(XBRLI + "context"):
        dimensions = {}
        for member in ctx.iter(XBRLDI + "explicitMember"):
            dimensions[member.get("dimension")] = member.text.strip()
        for member in ctx.iter(XBRLDI + "typedMember"):
            dimensions[member.get("dimension")] = "".join(member.itertext()).strip()
        
        dates = {}
        for key, tag in (("start", "startDate"), ("end", "endDate"), ("instant", "instant")):
            node = ctx.find(f"{XBRLI}period/{XBRLI}{tag}")
            dates[key] = None if node is None else node.text.strip()
        found[ctx.get("id")] = {**dates, "dimensions": dimensions}

    return found


def measures(node, path):
    return "*".join(m.text.strip() for m in node.findall(path))


def units(root):
    found = {}
    for unit in root.iter(XBRLI + "unit"):
        divide = unit.find(XBRLI + "divide")

        if divide is None:
            name = measures(unit, XBRLI + "measure")
        else:
            top = measures(divide, f"{XBRLI}unitNumerator/{XBRLI}measure")
            bottom = measures(divide, f"{XBRLI}unitDenominator/{XBRLI}measure")
            name = f"{top}/{bottom}"

        found[unit.get("id")] = name

    return found


def words_to_number(text):
    total = 0
    group = 0
    for word in text.lower().replace("-", " ").replace(",", " ").split():
        if word == "and":
            continue
        if word in WORDS:
            group += WORDS[word]
        elif word == "hundred" and group:
            group *= 100
        elif word in BIG and group:
            total += group * BIG[word]
            group = 0
        else:
            raise ValueError(f"unknown number word: {text!r}")

    return Decimal(total + group)


def parse_number(text, fmt):
    if fmt == "ixt:fixed-zero":
        return Decimal(0)
    if fmt == "ixt-sec:numwordsen":
        if not text.strip():
            raise ValueError("empty number words")
        return words_to_number(text)
    if fmt == "ixt:num-dot-decimal":
        cleaned = "".join(text.split()).replace(",", "")
    elif fmt is None:
        cleaned = text.strip()
    else:
        raise ValueError(f"unknown format: {fmt}")
    if not PLAIN_NUMBER.fullmatch(cleaned):
        raise ValueError(f"not a number: {text!r} (format {fmt})")
    
    return Decimal(cleaned)


def parse_value(text, fmt, scale, sign):
    value = parse_number(text, fmt).scaleb(int(scale or 0))
    return -value if sign == "-" else value


def extract_facts(root):
    context_map = contexts(root)
    unit_map = units(root)
    hidden = set(root.findall(f".//{IX}header//{IX}nonFraction"))
    facts = []

    for el in root.iter(IX + "nonFraction"):
        nil = el.get(NIL) in ("true", "1")
        text = "".join(el.itertext())
        value = None

        if not nil:
            value = parse_value(text, el.get("format"), el.get("scale"), el.get("sign"))

        facts.append({
            "id": el.get("id"),
            "name": el.get("name"),
            **context_map[el.get("contextRef")],
            "unit": unit_map[el.get("unitRef")],
            "decimals": el.get("decimals"),
            "scale": el.get("scale"),
            "sign": el.get("sign"),
            "format": el.get("format"),
            "text": text,
            "value": value,
            "nil": nil,
            "hidden": el in hidden
        })

    return facts


def agree(a, b):
    if a["nil"] or b["nil"]:
        return a["nil"] and b["nil"]
    known = [int(f["decimals"]) for f in (a,b) if f["decimals"] != "INF"]

    if not known:
        return a["value"] == b["value"]
    limit = Decimal("0.5").scaleb(-min(known))

    return abs(a["value"] - b["value"]) <= limit


def check_duplicates(facts):
    groups = {}

    for f in facts:
        key = (f["name"], f["start"], f["end"], f["instant"],
               tuple(sorted(f["dimensions"].items())), f["unit"])
        groups.setdefault(key, []).append(f)

    for key, group in groups.items():
        for a, b in combinations(group, 2):
            if not agree(a, b):
                raise ValueError(f"facts disagree: {key}: {a['value']} and {b['value']}")


def to_json_record(fact):
    value = fact["value"]
    return {**fact, "value": None if value is None else format(value, "f")}
