"""Offline tests: parsing, matching, de-duplication and pipeline wiring with a fake TinyFish."""
from finder.discover import Candidate, classify, ats_company
from finder.extract import clean_title, extract, internship_confidence, parse_date, parse_fields
from finder.models import NOT_STATED, Posting
from finder.normalize import normalise
from finder.profile import build_request
from finder.rank import rank
from finder.skills import extract_skills
from finder.verify import verify

GH_PAGE = """# Data Science Intern
**Location:** Bengaluru, India (Hybrid)
## About the role
Work with Python, SQL and pandas to build machine learning models.
## Eligibility
Students graduating in 2027 or 2028 pursuing B.Tech/BE.
**Duration:** 6 months
**Stipend:** ₹40,000 per month
Apply by 15 Jan 2027
"""


def test_parse_date_formats():
    assert parse_date("Apply by 15 Jan' 27") == "2027-01-15"
    assert parse_date("Deadline: January 5, 2027") == "2027-01-05"
    assert parse_date("Last date 05/02/2027") == "2027-02-05"
    assert parse_date("closes soon") is None


def test_parse_fields_never_invents():
    f = parse_fields("We are hiring an intern. Great team.")
    for k in ("deadline", "stipend", "eligibility", "duration", "location"):
        assert f[k] == NOT_STATED


def test_parse_fields_extracts():
    f = parse_fields(GH_PAGE)
    assert f["deadline"] == "2027-01-15"
    assert "40,000" in f["stipend"]
    assert f["duration"].startswith("6")
    assert f["work_mode"] == "hybrid"
    assert f["location"].startswith("Bengaluru")
    assert "2027" in f["eligibility"]
    assert {"python", "sql", "machine learning"} <= set(f["skills_required"])


def test_rolling_deadline():
    assert parse_fields("Applications are reviewed on a rolling basis.")["deadline"] == "rolling"


def test_skills_synonyms_not_substrings():
    assert "machine learning" in extract_skills("experience with scikit-learn")
    assert "machine learning" not in extract_skills("strong HTML skills")
    assert "react" in extract_skills("ReactJS developer")


def test_titles_and_classification():
    assert clean_title("Job Application for ML Intern at Postman") == ("ML Intern", "Postman")
    assert classify("https://boards.greenhouse.io/postman/jobs/123") == "employer-linked ATS"
    assert classify("https://internshala.com/internship/detail/x") == "job platform"
    assert classify("https://careers.razorpay.com/x") == "official career site"
    assert ats_company("https://jobs.lever.co/cred/abc") == "Cred"
    assert internship_confidence("Senior Data Scientist", "") < 0.3
    assert internship_confidence("Summer Analyst 2027", "") > 0.8


def _p(title, company, src, url, skills, **kw):
    return Posting(company=company, role_title=title, source_type=src, source_url=url, apply_url=url,
                   skills_required=skills, all_source_urls=[url], confidence=0.9, **kw)


def test_dedupe_keeps_links_and_prefers_authority():
    a = _p("Data Science Intern", "Acme", "job platform", "https://internshala.com/a", ["python"], stipend="₹10,000/month")
    b = _p("Data Science Internship", "Acme Pvt Ltd", "employer-linked ATS", "https://boards.greenhouse.io/acme/jobs/1", ["sql"])
    out = normalise([a, b])
    assert len(out) == 1
    m = out[0]
    assert m.preferred_source.startswith("https://boards.greenhouse.io")
    assert set(m.all_source_urls) >= {"https://internshala.com/a", "https://boards.greenhouse.io/acme/jobs/1"}
    assert m.stipend == "₹10,000/month"


def test_different_profiles_rank_differently():
    ds = _p("Data Science Intern", "A", "employer-linked ATS", "u1", ["python", "machine learning", "sql"])
    fe = _p("Frontend Developer Intern", "B", "employer-linked ATS", "u2", ["react", "javascript", "html/css"])
    r1 = build_request("discover", "Python, ML, SQL", "data science", "B.Tech", 2030)
    r2 = build_request("discover", "React, JavaScript, HTML", "frontend developer", "B.Tech", 2030)
    top1 = rank([ds, fe], r1.profile)[0].company
    top2 = rank([ds, fe], r2.profile)[0].company
    assert (top1, top2) == ("A", "B")


def test_target_mode_requires_companies():
    import pytest
    with pytest.raises(ValueError):
        build_request("target", "python", "swe", "B.Tech", 2030, targets_text="")


class FakeTF:
    """Mimics TinyFish responses so the pipeline can be tested without credits."""
    max_agent_runs = 0
    agent_runs_used = 0
    calls = {}

    def fetch(self, urls, links=False, use_cache=True):
        res, errs = [], []
        for u in urls:
            if u == "https://jobs.example.com/careers":
                res.append({"url": u, "title": "Careers", "text": "Open roles " * 80,
                            "links": [{"url": "/careers/data-science-intern", "text": "Data Science Intern"},
                                      {"url": "/careers/senior-engineer", "text": "Senior Engineer"}]})
            elif u == "https://jobs.example.com/careers/data-science-intern":
                res.append({"url": u, "title": "Data Science Intern | Example", "text": GH_PAGE * 2})
            elif "dead" in u:
                errs.append({"url": u, "error": "timeout"})
        return res, errs

    def agent(self, *a, **k):
        raise AssertionError("agent should not be called in this test")


def test_listing_page_followed_and_failure_reported():
    cands = [Candidate("https://jobs.example.com/careers", "Careers", "", "official career site", "Example"),
             Candidate("https://dead.example.com/jobs", "x", "", "official career site")]
    postings, failures, coverage = extract(FakeTF(), cands, "discover", log=lambda *_: None)
    assert [p.role_title for p in postings] == ["Data Science Intern"]
    assert postings[0].deadline == "2027-01-15"
    assert any("dead" in f["source"] for f in failures)
    verify(FakeTF(), postings, log=lambda *_: None)
    assert postings[0].status in {"open", "closed"}  # deadline relative to today's date
