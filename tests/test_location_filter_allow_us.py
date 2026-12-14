"""location_filter.allow_us = false drops US roles from a non-US search."""
import pytest

import scrape_jobs


@pytest.fixture
def uk_only(monkeypatch):
    monkeypatch.setattr(scrape_jobs, "ALLOW_US", False)
    monkeypatch.setattr(scrape_jobs, "TARGET_LOCATIONS", ["london", "united kingdom", "england", "remote", "singapore"])
    monkeypatch.setattr(scrape_jobs, "_TARGETED_COUNTRY_RE",
                        scrape_jobs.re.compile(r"\b(?:united kingdom|england|uk|singapore)\b"))


@pytest.mark.parametrize("loc", ["Irvine, CA", "Richmond, VA", "Austin, TX", "Davidson, NC",
                                 "New York, New York, United States", "Remote, US", "Remote - USA",
                                 "California"])
def test_us_rejected(uk_only, loc):
    assert scrape_jobs.is_target_location(loc) is False


@pytest.mark.parametrize("loc", ["London, ENG, UK", "Richmond, England, United Kingdom", "Remote, UK",
                                 "Washington, England, United Kingdom", "Singapore, S00, Singapore", "Remote"])
def test_targets_kept(uk_only, loc):
    assert scrape_jobs.is_target_location(loc) is True


def test_default_still_accepts_us(monkeypatch):
    monkeypatch.setattr(scrape_jobs, "ALLOW_US", True)
    assert scrape_jobs.is_target_location("Austin, TX") is True
