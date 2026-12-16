"""NPI check digit helpers.

An NPI is 10 digits. The last digit is a Luhn check digit computed over the
first 9 digits with the card issuer prefix 80840 in front of them, as CMS
describes in its NPI check digit standard.
"""

import random

PREFIX = "80840"


def luhn_check_digit(payload: str) -> int:
    """Return the Luhn check digit for a string of digits."""
    total = 0
    # Walk from the right. The digit next to the (future) check digit is doubled.
    for i, ch in enumerate(reversed(payload)):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return (10 - total % 10) % 10


def npi_check_digit(base9: str) -> int:
    if len(base9) != 9 or not base9.isdigit():
        raise ValueError("NPI base must be 9 digits")
    return luhn_check_digit(PREFIX + base9)


def is_valid_npi(npi: str) -> bool:
    if not isinstance(npi, str) or len(npi) != 10 or not npi.isdigit():
        return False
    return npi_check_digit(npi[:9]) == int(npi[9])


def fake_npi(rng: random.Random, entity_type: int = 1) -> str:
    """Random checksum valid NPI. Type 1 (individual) starts with 1, type 2 with 2.

    These numbers are random. They are not looked up anywhere and any match
    with a real NPI is a coincidence.
    """
    if entity_type not in (1, 2):
        raise ValueError("entity_type must be 1 or 2")
    base = str(entity_type) + "".join(str(rng.randint(0, 9)) for _ in range(8))
    return base + str(npi_check_digit(base))
