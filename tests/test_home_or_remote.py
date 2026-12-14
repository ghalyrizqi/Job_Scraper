"""location_filter.home_terms: outside the home area a role must be clearly remote."""
import pytest

import scrape_jobs


@pytest.fixture
def london(monkeypatch):
    monkeypatch.setattr(scrape_jobs, "HOME_TERMS", ["london", "hendon", "richmond"])


def job(location, description="", ats="LinkedIn", remote_query=True):
    return {"location": location, "description": description, "ats": ats,
            "remote_query": remote_query, "title": "Data Engineer"}


@pytest.mark.parametrize("j", [
    job("London, England, United Kingdom", "Hybrid, 3 days a week in the office", remote_query=False),
    job("Hendon, ENG, UK", ats="Indeed", remote_query=None),
    job("Remote, UK", ats="Indeed"),
    job("United Kingdom", "Hybrid role"),                       # country-level listing
    job("Manchester, England, United Kingdom", "This is a fully remote role across the UK."),
    job("Leeds, England, United Kingdom", ""),                  # sparse card from the remote search
    job("Woking, ENG, UK", ats="Indeed", remote_query=False),   # Indeed London-radius search
])
def test_kept(london, j):
    assert scrape_jobs.fits_home_or_remote(j) is True


@pytest.mark.parametrize("j", [
    job("Manchester, England, United Kingdom", "Hybrid working: 2 days per week in our Manchester office."),
    job("Edinburgh, Scotland, United Kingdom", "Remote options available, but on-site at our Edinburgh hub."),
    job("Glasgow, Scotland, United Kingdom", "Join our Glasgow team."),
    job("Manchester, England, United Kingdom", "Great team.", remote_query=False),  # LinkedIn London search stray
])
def test_dropped(london, j):
    assert scrape_jobs.fits_home_or_remote(j) is False


def test_unset_keeps_everything(monkeypatch):
    monkeypatch.setattr(scrape_jobs, "HOME_TERMS", [])
    assert scrape_jobs.fits_home_or_remote(job("Glasgow, Scotland, United Kingdom", "onsite")) is True
