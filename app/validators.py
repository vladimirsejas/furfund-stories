"""Registration-number checks. Which one applies to a country is decided by `registration_check` in country_rules.json."""
import re


def _cnpj(value: str) -> str | None:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) != 14 or len(set(digits)) == 1:
        return None

    def digit(base: str, weights: list[int]) -> str:
        remainder = sum(int(n) * w for n, w in zip(base, weights)) % 11
        return str(0 if remainder < 2 else 11 - remainder)

    first = digit(digits[:12], [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    second = digit(digits[:12] + first, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return digits if digits[-2:] == first + second else None


CHECKS = {"cnpj": _cnpj}


def check_registration(check: str | None, value: str) -> str | None:
    """Return the number in its stored form, or None when it fails the country's check.

    A country without a check (or an unknown check name) accepts the text as typed.
    """
    function = CHECKS.get(check or "")
    return function(value) if function else value


def valid_cnpj(value: str) -> bool:
    return _cnpj(value) is not None
