"""Stage 5: transparent 0-100 scoring against the profile and preferences.

Weights: skills 50, role fit 20, preferences 20, eligibility 10.
Preferences lower the score but never silently remove a relevant role.
"""
from __future__ import annotations

import re
from datetime import date

from .models import NOT_STATED, Posting, Profile
from .skills import extract_skills


def _months(duration: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(month|week)", (duration or "").lower())
    if not m:
        return None
    n = float(m.group(1))
    return n if m.group(2) == "month" else n / 4.3


def _stipend_inr(stipend: str) -> int | None:
    s = (stipend or "").lower().replace(",", "")
    m = re.search(r"(?:₹|inr|rs\.?)\s*(\d+(?:\.\d+)?)\s*(k|lakh)?", s) or re.search(r"(\d{4,6})\s*(?:/|per)\s*month", s)
    if not m:
        return None
    v = float(m.group(1))
    unit = m.group(2) if m.lastindex and m.lastindex >= 2 else None
    if unit == "k":
        v *= 1000
    elif unit == "lakh":
        v *= 100000
    return int(v)


def score(p: Posting, prof: Profile) -> Posting:
    reasons = []
    req = set(p.skills_required) or set(extract_skills(p.role_title))
    have = set(prof.skills)
    matched = sorted(req & have)
    missing = sorted(req - have)

    if req:
        skill_pts = 50 * len(matched) / len(req)
    else:
        skill_pts = 20  # posting lists no skills: neutral, not zero
        reasons.append("posting lists no specific skills")
    if matched:
        reasons.append(f"matches {len(matched)}/{len(req) or len(matched)} required skills")

    title = p.role_title.lower() + " " + p.description[:400].lower()
    role_pts = 0
    for r in prof.roles:
        words = [w for w in re.findall(r"[a-z]+", r.lower()) if len(w) > 2 and w not in {"intern", "internship"}]
        if words and all(w in title for w in words):
            role_pts = 20
            reasons.append(f"role matches '{r}'")
            break
        if words and any(w in title for w in words):
            role_pts = max(role_pts, 12)
    if role_pts == 12:
        reasons.append("partly matches preferred role")
    if prof.domains and any(d in title for d in prof.domains):
        role_pts = min(20, role_pts + 5)

    pref = 20.0
    loc = (p.location + " " + p.work_mode).lower()
    if prof.locations and not any(l in loc for l in prof.locations) and "remote" not in loc:
        pref -= 7 if p.location != NOT_STATED else 3
        if p.location != NOT_STATED:
            reasons.append("outside preferred location")
    if prof.work_mode != "any" and p.work_mode != NOT_STATED and p.work_mode != prof.work_mode:
        pref -= 5
        reasons.append(f"{p.work_mode}, you prefer {prof.work_mode}")
    months = _months(p.duration)
    if prof.min_duration_months and months is not None and months < prof.min_duration_months:
        pref -= 4
        reasons.append("shorter than your minimum duration")
    stip = _stipend_inr(p.stipend)
    if prof.min_stipend_inr and stip is not None and stip < prof.min_stipend_inr:
        pref -= 4
        reasons.append("stipend below your minimum")
    if "unpaid" in p.stipend.lower() and prof.min_stipend_inr:
        pref -= 4

    elig_pts = 6.0
    el = p.eligibility.lower()
    if prof.grad_year and p.eligibility != NOT_STATED:
        years = {int(y) for y in re.findall(r"20\d\d", el)}
        if years:
            if prof.grad_year in years:
                elig_pts = 10
                reasons.append(f"open to {prof.grad_year} batch")
            else:
                elig_pts = 0
                reasons.append(f"batch restriction {sorted(years)} may exclude you")
    if re.search(r"final[- ]year|pre-final", el) and prof.grad_year and prof.grad_year - date.today().year > 2:
        elig_pts = 0
        reasons.append("asks for final/pre-final year students")

    total = skill_pts + role_pts + max(pref, 0) + elig_pts
    total *= 0.6 + 0.4 * p.confidence  # low internship confidence lowers rank
    if p.status == "closed":
        total *= 0.3
    p.match_score = int(round(min(total, 100)))
    p.matched_skills = matched
    p.missing_skills = missing
    p.match_rationale = "; ".join(reasons) or "general fit"
    return p


def rank(postings: list[Posting], prof: Profile) -> list[Posting]:
    for p in postings:
        score(p, prof)
    return sorted(postings, key=lambda p: (p.status == "open", p.match_score), reverse=True)
