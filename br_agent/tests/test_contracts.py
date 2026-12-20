from datetime import date

import pytest

from br_agent.data.contracts import parse_secid, secid, shortname


def test_secid_and_shortname():
    assert secid(2027, 1) == "BRF7"
    assert secid(2026, 12) == "BRZ6"
    assert shortname(2027, 1) == "BR-1.27"


@pytest.mark.parametrize("code,around,expected", [
    ("BRF7", date(2026, 12, 20), (2027, 1)),
    ("BRZ6", date(2026, 12, 20), (2026, 12)),
    ("BRH0", date(2029, 11, 1), (2030, 3)),
])
def test_parse_secid(code, around, expected):
    assert parse_secid(code, around) == expected


def test_parse_rejects_other_codes():
    with pytest.raises(ValueError):
        parse_secid("SiH7", date(2026, 12, 1))
