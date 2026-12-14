"""Salary from job descriptions (£/€) and currency-aware formatting."""
import pytest

from scrape_jobs import format_salary, salary_from_text


@pytest.mark.parametrize("text, want", [
    ("£70,000 - £105,000 a year", "£70k–£105k/yr"),
    ("Salary: £61,000 -£70,000 per annum", "£61k–£70k/yr"),
    ("up to £80k + bonus", "£80k/yr"),
    ("Day rate: £550 - £650 per day", "£550–£650/day"),
    ("Rate £45 p/h", "£45/hr"),
    ("€90k–€110k", "€90k–€110k/yr"),
])
def test_found(text, want):
    assert salary_from_text(text) == want


@pytest.mark.parametrize("text", [
    "Learning budget £1,000/year",   # perk, not pay
    "£3 coffee",
    "Our $401k match",               # $ prose is ignored
    "",
])
def test_ignored(text):
    assert salary_from_text(text) == ""


def test_prefers_salary_cue_over_other_amounts():
    text = "We raised £50,000,000. Salary: £80,000 - £90,000 per annum."
    assert salary_from_text(text) == "£80k–£90k/yr"


def test_format_salary_currency():
    assert format_salary(70000, None, "yearly", currency="GBP") == "£70k/yr"
    assert format_salary(150000, 190000, "yearly") == "$150k–$190k/yr"   # default stays USD


@pytest.mark.parametrize("text", [
    "A one-off £300 work from home budget",
    "a £1,500 referral bonus once the person passes probation",
    "£500 towards your home office setup",
])
def test_bare_small_amounts_are_perks(text):
    assert salary_from_text(text) == ""
