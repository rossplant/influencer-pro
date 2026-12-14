"""Every account holder must confirm they are 18 or over. No date of birth is collected."""

from __future__ import annotations

RULE = "All users must be 18 or over."
AGE_TICK = "I confirm I'm 18 or over"


def minimum_age() -> int:
    return 18


def check_signup(*, attested: bool, born=None, on=None) -> str:
    """Return an error when the 18+ box is not ticked. A date of birth is not accepted."""
    del born, on
    if not attested:
        return RULE
    return ""


def parse_born(raw: str) -> tuple[None, str]:
    """Dates of birth are no longer accepted. A leftover value is ignored."""
    del raw
    return None, ""
