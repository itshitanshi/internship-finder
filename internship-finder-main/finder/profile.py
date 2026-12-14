"""Stage 1: capture and normalise the student's input into a typed Profile."""
from __future__ import annotations

import re

from .models import Profile, SearchRequest
from .skills import canonicalize, extract_skills


def _split(s: str) -> list[str]:
    return [x.strip() for x in re.split(r"[,\n;/|]", s or "") if x.strip()]


def build_request(mode: str, skills_text: str, roles_text: str, degree: str,
                  grad_year: int | None, resume_text: str = "", locations_text: str = "",
                  work_mode: str = "any", min_duration: int = 0, min_stipend: int = 0,
                  domains_text: str = "", targets_text: str = "",
                  max_results: int = 30, max_agent_runs: int = 5) -> SearchRequest:
    mode = mode.lower()
    if mode not in {"discover", "target", "hybrid"}:
        raise ValueError("mode must be discover, target or hybrid")

    skills = canonicalize(_split(skills_text))
    # Only job-relevant skills are taken from the resume; nothing else is kept.
    skills = list(dict.fromkeys(skills + extract_skills(resume_text)))
    roles = _split(roles_text)
    if not skills and not roles:
        raise ValueError("Add at least one skill or preferred role")
    targets = [t for t in (x.strip() for x in (targets_text or "").splitlines()) if t]
    if mode in {"target", "hybrid"} and not targets and mode == "target":
        raise ValueError("Target-company mode needs at least one company or careers URL")

    profile = Profile(
        skills=skills,
        roles=roles or ["software engineering"],
        degree=degree.strip(),
        grad_year=grad_year,
        locations=[l.lower() for l in _split(locations_text)],
        work_mode=work_mode.lower(),
        min_duration_months=int(min_duration or 0),
        min_stipend_inr=int(min_stipend or 0),
        domains=[d.lower() for d in _split(domains_text)],
    )
    return SearchRequest(mode=mode, profile=profile, target_companies=targets,
                         max_results=max_results, max_agent_runs=max_agent_runs)
