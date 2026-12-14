"""Stage 4: normalise and de-duplicate cross-posted roles, keeping every link."""
from __future__ import annotations

import re

from .models import NOT_STATED, Posting

AUTHORITY = {"official career site": 3, "employer-linked ATS": 2, "job platform": 1}


def _norm(s: str) -> str:
    s = (s or "").lower()
    s = re.sub(r"\b(inc|ltd|pvt|private|limited|llc|technologies|technology|labs|india)\b", "", s)
    s = re.sub(r"\b(intern(ship)?|trainee|summer|202\d|\d{4})\b", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


def normalise(postings: list[Posting]) -> list[Posting]:
    for p in postings:
        p.work_mode = (p.work_mode or NOT_STATED).lower()
        if p.work_mode in {"onsite", "on site", "in-office", "office"}:
            p.work_mode = "on-site"
        p.company = re.sub(r"\s+", " ", p.company).strip() or NOT_STATED
        p.role_title = re.sub(r"\s+", " ", p.role_title).strip()

    groups: dict[tuple[str, str], list[Posting]] = {}
    for p in postings:
        groups.setdefault((_norm(p.company), _norm(p.role_title)), []).append(p)

    merged: list[Posting] = []
    for group in groups.values():
        group.sort(key=lambda p: (AUTHORITY.get(p.source_type, 0), len(p.description)), reverse=True)
        best = group[0]
        urls: list[str] = []
        for g in group:
            urls += [g.apply_url, g.source_url] + g.all_source_urls
            # Fill gaps from other copies only with values those sources actually stated.
            for f in ("location", "duration", "stipend", "eligibility", "deadline", "work_mode", "posted_date"):
                if getattr(best, f) == NOT_STATED and getattr(g, f) != NOT_STATED:
                    setattr(best, f, getattr(g, f))
            best.skills_required = list(dict.fromkeys(best.skills_required + g.skills_required))
        best.all_source_urls = [u for u in dict.fromkeys(urls) if u]
        best.preferred_source = best.apply_url
        merged.append(best)
    return merged
