from __future__ import annotations

from dataclasses import dataclass, field, asdict

NOT_STATED = "not stated"


@dataclass
class Profile:
    skills: list[str]
    roles: list[str]
    degree: str = ""
    grad_year: int | None = None
    locations: list[str] = field(default_factory=list)
    work_mode: str = "any"            # any | remote | hybrid | on-site
    min_duration_months: int = 0
    min_stipend_inr: int = 0
    domains: list[str] = field(default_factory=list)


@dataclass
class SearchRequest:
    mode: str                          # discover | target | hybrid
    profile: Profile
    target_companies: list[str] = field(default_factory=list)
    max_results: int = 30
    max_agent_runs: int = 5


@dataclass
class Posting:
    company: str
    role_title: str
    source_type: str                   # official career site | employer-linked ATS | job platform
    source_url: str
    search_mode: str = ""
    location: str = NOT_STATED
    work_mode: str = NOT_STATED
    duration: str = NOT_STATED
    stipend: str = NOT_STATED
    eligibility: str = NOT_STATED
    skills_required: list[str] = field(default_factory=list)
    deadline: str = NOT_STATED         # ISO date | rolling | not stated
    posted_date: str = NOT_STATED
    apply_url: str = ""
    preferred_source: str = ""
    all_source_urls: list[str] = field(default_factory=list)
    retrieved_at: str = ""
    match_score: int = 0
    matched_skills: list[str] = field(default_factory=list)
    missing_skills: list[str] = field(default_factory=list)
    match_rationale: str = ""
    status: str = "unverified"         # open | closed | unverified
    confidence: float = 0.0
    via: str = "fetch"                 # fetch | agent
    description: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("description", None)
        return d


@dataclass
class SourceReport:
    url: str
    category: str
    ok: bool
    detail: str = ""
