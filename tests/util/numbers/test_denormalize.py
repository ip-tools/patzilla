# -*- coding: utf-8 -*-
import pytest

from patzilla.util.numbers.denormalize import (
    denormalize_patent,
    denormalize_patent_wo,
    denormalize_patent_wo_algo,
)


def make_patent(number, country="WO"):
    return {"country": country, "number": number, "kind": ""}


def test_denormalize_patent_none_and_non_wo():
    assert denormalize_patent(None) is None

    patent = make_patent("12345", country="DE")
    result = denormalize_patent(patent)
    assert result == patent
    assert result is not patent


def test_denormalize_wo_century_19():
    result = denormalize_patent(make_patent("1998016331"))
    assert result["number"] == "9816331"


def test_denormalize_wo_century_20():
    result = denormalize_patent(make_patent("2004000001"))
    assert result["number"] == "2004000001"


def test_denormalize_wo_other_century_is_unchanged():
    result = denormalize_patent(make_patent("1804000001"))
    assert result["number"] == "1804000001"


def test_denormalize_wo_two_digit_year():
    result = denormalize_patent(make_patent("02051231"))
    assert result["number"] == "02051231"

    result = denormalize_patent(make_patent("98123456"))
    assert result["number"] == "98123456"


def test_denormalize_wo_four_plus_five():
    result = denormalize_patent(make_patent("200310773"))
    assert result["number"] == "03010773"


def test_denormalize_wo_requires_country():
    with pytest.raises(AssertionError):
        denormalize_patent_wo({"country": "DE", "number": "123"})


@pytest.mark.parametrize(
    "fullyear,seqnumber,expected",
    [
        (2001, 123, "0100123"),
        (2002, 51230, "0251230"),
        (2002, 51231, "02051231"),
        (2003, 107732, "03107732"),
        (2004, 1, "2004000001"),
    ],
)
def test_denormalize_wo_algo_boundaries(fullyear, seqnumber, expected):
    assert denormalize_patent_wo_algo(fullyear, seqnumber) == expected


def test_demo_denormalization(capsys):
    from patzilla.util.numbers.denormalize import test_denormalization

    test_denormalization()
    output = capsys.readouterr().out
    assert "WO2002051230" in output
    assert "WO1998016331A3" in output
