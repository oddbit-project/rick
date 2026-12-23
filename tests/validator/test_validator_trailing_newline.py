import pytest

from rick.validator import Validator

FIELD_NAME = "field1"

# "$" also matches just before a final newline, so rules anchored with it
# accepted a valid value followed by "\n".
VALID = {
    "alpha": "abc",
    "alphanum": "abc1",
    "slug": "a-b_1",
    "md5": "a" * 32,
    "sha1": "a" * 40,
    "sha256": "a" * 64,
    "sha512": "a" * 128,
    "uuid": "12345678-1234-1234-1234-123456789abc",
    "mac": "00:11:22:33:44:ff",
}


@pytest.mark.parametrize("rule, value", VALID.items())
def test_issue24_claim1_trailing_newline_is_rejected(rule, value):
    v = Validator({FIELD_NAME: rule})
    assert v.is_valid({FIELD_NAME: value + "\n"}) is False


@pytest.mark.parametrize("rule, value", VALID.items())
def test_issue24_claim2_clean_value_is_accepted(rule, value):
    v = Validator({FIELD_NAME: rule})
    assert v.is_valid({FIELD_NAME: value}) is True
