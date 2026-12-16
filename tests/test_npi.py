import random

import pytest

from pipeline.npi import fake_npi, is_valid_npi, npi_check_digit


def test_cms_published_example():
    # CMS check digit example: base 123456789 gives check digit 3.
    assert npi_check_digit("123456789") == 3
    assert is_valid_npi("1234567893")


@pytest.mark.parametrize("bad", ["1234567890", "123456789", "12345678931", "12345678a3", "", None])
def test_rejects_bad_values(bad):
    assert not is_valid_npi(bad)


def test_fake_npis_are_valid_and_typed():
    rng = random.Random(7)
    for entity_type in (1, 2):
        for _ in range(500):
            npi = fake_npi(rng, entity_type)
            assert is_valid_npi(npi)
            assert npi[0] == str(entity_type)


def test_single_digit_change_is_caught():
    npi = "1234567893"
    for i in range(10):
        for d in "0123456789":
            if d != npi[i]:
                assert not is_valid_npi(npi[:i] + d + npi[i + 1:])
