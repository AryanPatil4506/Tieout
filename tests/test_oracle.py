from decimal import Decimal
import pytest
from lxml import etree
from corpus import oracle


DOC = b"""<html xmlns="http://www.w3.org/1999/xhtml"
 xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"
 xmlns:xbrli="http://www.xbrl.org/2003/instance"
 xmlns:xbrldi="http://xbrl.org/2006/xbrldi"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><body>
<ix:header><ix:resources>
<xbrli:context id="now"><xbrli:entity/><xbrli:period><xbrli:instant>2025-03-31</xbrli:instant></xbrli:period></xbrli:context>
<xbrli:context id="q"><xbrli:entity><xbrli:segment><xbrldi:explicitMember dimension="a:Axis">a:Member</xbrldi:explicitMember></xbrli:segment></xbrli:entity>
<xbrli:period><xbrli:startDate>2025-01-01</xbrli:startDate><xbrli:endDate>2025-03-31</xbrli:endDate></xbrli:period></xbrli:context>
<xbrli:unit id="usd"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
<xbrli:unit id="eps"><xbrli:divide><xbrli:unitNumerator><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unitNumerator>
<xbrli:unitDenominator><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unitDenominator></xbrli:divide></xbrli:unit>
</ix:resources></ix:header>
<p>(<ix:nonFraction name="x:Loss" contextRef="q" unitRef="usd" scale="3" sign="-" decimals="-3" format="ixt:num-dot-decimal">12,400</ix:nonFraction>)</p>
<p><ix:nonFraction name="x:Empty" contextRef="now" unitRef="eps" xsi:nil="true"/></p>
</body></html>"""


def fact(value, decimals, nil=False):
    return {"value": None if nil else Decimal(value), "decimals": decimals, "nil": nil}


def root():
    return etree.fromstring(DOC)


def test_contexts():
    found = oracle.contexts(root())
    assert found["now"] == {"start": None, "end": None, "instant": "2025-03-31", "dimensions": {}}
    assert found["q"]["dimensions"] == {"a:Axis": "a:Member"}
    assert found["q"]["start"] == "2025-01-01"


def test_units():
    assert oracle.units(root()) == {"usd": "iso4217:USD", "eps": "iso4217:USD/xbrli:shares"}


@pytest.mark.parametrize("text,fmt,scale,sign,expected", [
    ("12,400", "ixt:num-dot-decimal", "3", "-", "-12400000"),
    ("\u2014", "ixt:fixed-zero", "3", None, "0"),
    ("twenty-three", "ixt-sec:numwordsen", None, None, "23"),
    ("one hundred and five thousand", "ixt-sec:numwordsen", None, None, "105000"),
    ("no", "ixt-sec:numwordsen", None, None, "0"),
    ("4.35", None, "-2", None, "0.0435")
])
def test_parse_value(text, fmt, scale, sign, expected):
    assert oracle.parse_value(text, fmt, scale, sign) == Decimal(expected)


@pytest.mark.parametrize("text,fmt", [
    ("1", "ixt:new"),
    ("1,000", None),
    ("few", "ixt-sec:numwordsen"),
    ("-", "ixt:num-dot-decimal")
])
def test_bad_input_raises(text, fmt):
    with pytest.raises(ValueError):
        oracle.parse_value(text, fmt, None, None)


def test_extract_and_json():
    loss, empty = oracle.extract_facts(root())
    assert oracle.to_json_record(loss)["value"] == "-12400000"
    assert empty["nil"] and empty["value"] is None


def test_agree():
    assert oracle.agree(fact("611300000", "-3"), fact("611000000", "-6"))
    assert not oracle.agree(fact("611300000", "-3"), fact("612000000", "-6"))
    assert not oracle.agree(fact("5", "INF"), fact("6", "INF"))
    assert not oracle.agree(fact(0, None, nil=True), fact("0", "0"))


def test_duplicates_raise():
    loss = oracle.extract_facts(root())[0]
    oracle.check_duplicates([loss, dict(loss)])
    with pytest.raises(ValueError, match="disagree"):
        oracle.check_duplicates([loss, {**loss, "value": Decimal(1)}])
