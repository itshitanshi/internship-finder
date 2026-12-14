"""Stage 2: find candidate sources with TinySearch (free within the daily allowance)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

from .models import SearchRequest
from .skills import ROLE_SYNONYMS
from .tf_client import TinyFish, TinyFishError

ATS_DOMAINS = {
    "greenhouse.io": "greenhouse", "lever.co": "lever", "myworkdayjobs.com": "workday",
    "smartrecruiters.com": "smartrecruiters", "ashbyhq.com": "ashby",
    "workable.com": "workable", "recruitee.com": "recruitee", "keka.com": "keka",
    "darwinbox.in": "darwinbox", "zohorecruit.com": "zoho", "freshteam.com": "freshteam",
    "icims.com": "icims", "successfactors.com": "successfactors", "taleo.net": "taleo",
}
PLATFORM_DOMAINS = {
    "internshala.com", "linkedin.com", "naukri.com", "indeed.com", "in.indeed.com",
    "wellfound.com", "unstop.com", "glassdoor.com", "glassdoor.co.in", "foundit.in",
    "instahyre.com", "cutshort.io", "hirist.tech", "letsintern.com", "apna.co",
}
NOISE_DOMAINS = {"youtube.com", "reddit.com", "quora.com", "medium.com", "facebook.com",
                 "instagram.com", "x.com", "twitter.com", "wikipedia.org"}


@dataclass
class Candidate:
    url: str
    title: str
    snippet: str
    category: str          # employer-linked ATS | job platform | official career site
    company_hint: str = ""
    origin: str = "discover"   # discover | target


def domain(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def classify(url: str) -> str:
    d = domain(url)
    if any(d == k or d.endswith("." + k) for k in ATS_DOMAINS):
        return "employer-linked ATS"
    if any(d == k or d.endswith("." + k) for k in PLATFORM_DOMAINS):
        return "job platform"
    return "official career site"


def is_noise(url: str) -> bool:
    d = domain(url)
    return any(d == k or d.endswith("." + k) for k in NOISE_DOMAINS)


def ats_company(url: str) -> str:
    """Company slug from common ATS URL layouts, e.g. boards.greenhouse.io/<company>/jobs/1."""
    p = urlparse(url)
    d = domain(url)
    parts = [x for x in p.path.split("/") if x]
    if ("greenhouse.io" in d or "lever.co" in d or "ashbyhq.com" in d
            or "smartrecruiters.com" in d or "workable.com" in d) and parts:
        if parts[0] in {"embed", "job_app"}:
            return ""
        return parts[0].replace("-", " ").title()
    if "myworkdayjobs.com" in d:
        return d.split(".")[0].title()
    return ""


def _looks_relevant(r: dict) -> bool:
    text = f"{r.get('title', '')} {r.get('snippet', '')} {r.get('url', '')}".lower()
    return any(s in text for s in ROLE_SYNONYMS)


def discovery_queries(req: SearchRequest) -> list[str]:
    p = req.profile
    loc = p.locations[0] if p.locations else "India"
    if p.work_mode == "remote":
        loc = "remote"
    year = (p.grad_year - 1) if p.grad_year else ""
    qs = []
    for role in p.roles[:3]:
        qs += [
            f"{role} intern site:boards.greenhouse.io",
            f"{role} intern site:jobs.lever.co",
            f"{role} internship {loc} site:internshala.com",
            f"{role} internship {loc} {year} careers apply".strip(),
        ]
    for dom in p.domains[:2]:
        qs.append(f"{dom} {p.roles[0]} internship {loc} apply")
    return list(dict.fromkeys(qs))[:12]


def discover(tf: TinyFish, req: SearchRequest, log=print) -> tuple[list[Candidate], list[dict]]:
    """Returns candidates and a list of failed sources."""
    candidates: list[Candidate] = []
    failures: list[dict] = []
    seen: set[str] = set()

    def add(r: dict, origin: str, hint: str = ""):
        url = r.get("url", "")
        if not url or url in seen or is_noise(url):
            return
        seen.add(url)
        candidates.append(Candidate(url=url, title=r.get("title", ""), snippet=r.get("snippet", ""),
                                    category=classify(url), company_hint=hint or ats_company(url),
                                    origin=origin))

    if req.mode in {"target", "hybrid"}:
        for t in req.target_companies:
            if t.startswith("http"):
                add({"url": t, "title": t}, "target", hint="")
                continue
            q = f"{t} careers internship apply"
            log(f"Search (target): {q}")
            try:
                res = tf.search(q)
            except TinyFishError as e:
                failures.append({"source": q, "error": str(e)})
                continue
            slug = re.sub(r"[^a-z0-9]", "", t.lower())
            picked = 0
            for r in res:
                u = r.get("url", "")
                flat = re.sub(r"[^a-z0-9]", "", u.lower())
                if slug and slug in flat and not is_noise(u):
                    add(r, "target", hint=t)
                    picked += 1
                if picked >= 3:
                    break
            if picked == 0:
                failures.append({"source": t, "error": "No careers page found for this company"})

    if req.mode in {"discover", "hybrid"}:
        for q in discovery_queries(req):
            log(f"Search: {q}")
            try:
                res = tf.search(q)
            except TinyFishError as e:
                failures.append({"source": q, "error": str(e)})
                continue
            for r in res[:8]:
                if _looks_relevant(r):
                    add(r, "discover")

    return candidates, failures
