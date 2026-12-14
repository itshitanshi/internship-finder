"""Stage 3: read each source and return structured postings.

Strategy (cheapest first):
  1. Fetch (free) the candidate page with links.
  2. If it is a single posting -> parse it.
     If it is a listing page -> pull internship links from it and Fetch those.
  3. Only if the page is script-rendered (Fetch returns almost nothing) or needs
     filtering/pagination, spend one Agent run on it, within the session budget.
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone
from urllib.parse import urljoin

from .discover import Candidate, ats_company, classify, domain
from .models import NOT_STATED, Posting
from .skills import ROLE_SYNONYMS, extract_skills
from .tf_client import BudgetExceeded, TinyFish, TinyFishError

DETAIL_PATTERNS = [
    r"greenhouse\.io/[^/]+/jobs/\d+", r"jobs\.lever\.co/[^/]+/[0-9a-f-]{20,}",
    r"internshala\.com/internship/detail/", r"myworkdayjobs\.com/.+/job/",
    r"jobs\.smartrecruiters\.com/[^/]+/\d+", r"jobs\.ashbyhq\.com/[^/]+/[0-9a-f-]{20,}",
    r"linkedin\.com/jobs/view/", r"apply\.workable\.com/[^/]+/j/", r"/jobs?/[\w-]*\d{4,}",
    r"/(careers?|jobs?)/[^?#]*intern[^/?#]*$", r"[?&](gh_jid|jobid|job_id|jid)=",
]
SENIOR = re.compile(r"\b(senior|sr\.?|lead|manager|director|principal|staff|head of|vp)\b", re.I)
CITIES = ["bengaluru", "bangalore", "mumbai", "pune", "hyderabad", "chennai", "delhi", "new delhi",
          "gurugram", "gurgaon", "noida", "kolkata", "ahmedabad", "vellore", "kochi", "jaipur",
          "chandigarh", "coimbatore", "indore", "singapore", "london", "san francisco", "new york",
          "remote"]
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

AGENT_LIST_SCHEMA = {
    "type": "object",
    "properties": {
        "blocked": {"type": "boolean"},
        "postings": {"type": "array", "items": {"type": "object", "properties": {
            "title": {"type": "string"}, "url": {"type": "string"},
            "location": {"type": "string"}}, "required": ["title", "url"]}},
    },
    "required": ["postings"],
}
AGENT_DETAIL_SCHEMA = {
    "type": "object",
    "properties": {
        "blocked": {"type": "boolean"}, "title": {"type": "string"},
        "company": {"type": "string"}, "location": {"type": "string"},
        "work_mode": {"type": "string"}, "duration": {"type": "string"},
        "stipend": {"type": "string"}, "deadline": {"type": "string"},
        "eligibility": {"type": "string"}, "description": {"type": "string"},
        "apply_url": {"type": "string"}, "is_closed": {"type": "boolean"},
    },
}


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def is_detail_url(url: str) -> bool:
    return any(re.search(p, url, re.I) for p in DETAIL_PATTERNS)


# ---------------- parsing helpers ----------------
def parse_date(s: str) -> str | None:
    """Return ISO date from common formats, else None. Never guesses a missing year."""
    s = s.strip().lower().replace(",", " ").replace("'", " ")
    s = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", s)
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        y, mo, d = map(int, m.groups())
        return _iso(y, mo, d)
    m = re.search(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})\b", s)
    if m:  # Indian convention: day/month/year
        d, mo, y = map(int, m.groups())
        return _iso(y + 2000 if y < 100 else y, mo, d)
    m = re.search(r"\b(\d{1,2})\s+([a-z]{3,9})\s+(\d{2,4})\b", s)
    if m and m.group(2)[:3] in MONTHS:
        y = int(m.group(3))
        return _iso(y + 2000 if y < 100 else y, MONTHS[m.group(2)[:3]], int(m.group(1)))
    m = re.search(r"\b([a-z]{3,9})\s+(\d{1,2})\s+(\d{4})\b", s)
    if m and m.group(1)[:3] in MONTHS:
        return _iso(int(m.group(3)), MONTHS[m.group(1)[:3]], int(m.group(2)))
    return None


def _iso(y: int, mo: int, d: int) -> str | None:
    try:
        return date(y, mo, d).isoformat()
    except ValueError:
        return None


def _line_with(text: str, pattern: str, width: int = 220) -> str | None:
    for line in text.splitlines():
        if re.search(pattern, line, re.I):
            line = re.sub(r"[*_#>`|]+", " ", line)
            line = re.sub(r"\s+", " ", line).strip()
            if line:
                return line[:width]
    return None


def _after_label(text: str, label: str, width: int = 120) -> str | None:
    """Value on the same line after 'Label:' or on the next non-empty line."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        clean = re.sub(r"[*_#>`|]+", " ", line).strip()
        m = re.match(rf"^\s*(?:{label})\b\s*[:\-]?\s*(?P<val>.*)$", clean, re.I)
        if m:
            val = m.group("val").strip()
            if not val:
                for nxt in lines[i + 1:i + 4]:
                    nxt = re.sub(r"[*_#>`|]+", " ", nxt).strip()
                    if nxt:
                        val = nxt
                        break
            if val:
                return re.sub(r"\s+", " ", val)[:width]
    return None


def parse_fields(text: str) -> dict:
    t = text or ""
    low = t.lower()
    out: dict = {}

    # deadline
    if re.search(r"rolling basis|rolling admission|rolling applications|applications are reviewed on a rolling", low):
        out["deadline"] = "rolling"
    else:
        line = _line_with(t, r"apply by|deadline|last date|applications? close|apply before|closing date")
        iso = parse_date(line) if line else None
        if not iso and line:
            nxt = _after_label(t, r"(apply by|deadline|last date to apply|closing date)")
            iso = parse_date(nxt) if nxt else None
        out["deadline"] = iso or NOT_STATED

    line = _line_with(t, r"posted (on|date)|date posted")
    out["posted_date"] = (parse_date(line) if line else None) or NOT_STATED

    # stipend: keep wording as stated
    s = _after_label(t, r"(stipend|compensation|salary|pay)")
    if not s:
        s = _line_with(t, r"(₹|inr|rs\.?)\s?[\d,]+.*(month|/mo|per)|stipend", 160)
    if s and re.search(r"[\d₹$]|unpaid|performance based|competitive", s, re.I):
        out["stipend"] = s
    else:
        out["stipend"] = NOT_STATED

    d = _after_label(t, r"duration")
    if not d:
        m = re.search(r"\b(\d{1,2}(?:\s*-\s*\d{1,2})?)\s*(months?|weeks?)\b", low)
        d = m.group(0) if m else None
    out["duration"] = d if d else NOT_STATED

    loc = _after_label(t, r"(location|locations|office location|job location)", 100)
    if not loc:
        found = [c for c in CITIES if re.search(rf"\b{re.escape(c)}\b", low)]
        loc = ", ".join(dict.fromkeys(x.title() for x in found[:3])) if found else None
    out["location"] = loc or NOT_STATED

    if re.search(r"\bhybrid\b", low):
        out["work_mode"] = "hybrid"
    elif re.search(r"work from home|\bremote\b|\bwfh\b", low):
        out["work_mode"] = "remote"
    elif re.search(r"on-?site|in-office|work from office|in office", low):
        out["work_mode"] = "on-site"
    else:
        out["work_mode"] = NOT_STATED

    elig = []
    for line in t.splitlines():
        if re.search(r"eligib|batch|graduating in|graduation year|pursuing|currently enrolled|"
                     r"year of study|who can apply|class of 20\d\d|final[- ]year|pre-final", line, re.I):
            c = re.sub(r"[*_#>`|]+", " ", line)
            c = re.sub(r"\s+", " ", c).strip()
            if 10 < len(c) < 400:
                elig.append(c)
        if len(elig) >= 3:
            break
    out["eligibility"] = " | ".join(elig) if elig else NOT_STATED
    out["skills_required"] = extract_skills(t)
    return out


def clean_title(raw: str) -> tuple[str, str]:
    """Return (role_title, company_from_title)."""
    raw = (raw or "").strip()
    m = re.match(r"job application for (.+?) at (.+)$", raw, re.I)          # Greenhouse
    if m:
        return m.group(1).strip(), m.group(2).strip()
    m = re.match(r"(.+?internship) (?:at|in) (.+?)(?:\s*[|\-–].*)?$", raw, re.I)  # Internshala
    if m and "internshala" not in m.group(2).lower():
        return m.group(1).strip(), m.group(2).strip()
    parts = [p.strip() for p in re.split(r"\s[|–—-]\s", raw) if p.strip()]
    if len(parts) >= 2:
        # Lever style "Company - Title": the part with an intern word is the title
        for i, p in enumerate(parts):
            if any(s in p.lower() for s in ROLE_SYNONYMS):
                others = [x for j, x in enumerate(parts) if j != i]
                return p, others[0]
        return parts[0], parts[1]
    return raw, ""


def internship_confidence(title: str, text: str) -> float:
    tl = title.lower()
    if any(s in tl for s in ROLE_SYNONYMS):
        return 0.9 if not SENIOR.search(title) else 0.4
    if SENIOR.search(title) or "full-time" in tl or "full time" in tl:
        return 0.05
    low = (text or "").lower()
    if low.count("intern") >= 2:
        return 0.5
    return 0.1


def _links(res: dict, base: str) -> list[tuple[str, str]]:
    out = []
    for l in res.get("links") or []:
        if isinstance(l, str):
            href, txt = l, ""
        elif isinstance(l, dict):
            href = l.get("url") or l.get("href") or ""
            txt = l.get("text") or l.get("title") or ""
        else:
            continue
        if href:
            out.append((urljoin(base, href), txt))
    # Also catch markdown links in the text
    for txt, href in re.findall(r"\[([^\]]{2,120})\]\((https?://[^)\s]+)\)", res.get("text") or ""):
        out.append((href, txt))
    return out


def internship_links(res: dict, base: str) -> list[str]:
    found = []
    for href, txt in _links(res, base):
        h = href.lower()
        if any(x in h for x in ("login", "signin", "sign-in", "register", "/apply?", "linkedin.com/company")):
            continue
        intern_word = any(s in (txt + " " + h).lower() for s in ROLE_SYNONYMS)
        if is_detail_url(href) and (intern_word or "internshala" in h):
            found.append(href.split("#")[0])
        elif intern_word and re.search(r"/(jobs?|careers?|positions?|openings?|internship)/", h):
            found.append(href.split("#")[0])
    return list(dict.fromkeys(found))


# ---------------- main extraction ----------------
def _posting_from_fetch(res: dict, cand: Candidate | None, mode: str) -> Posting | None:
    url = res.get("final_url") or res.get("url") or ""
    text = res.get("text") or ""
    title, comp = clean_title(res.get("title") or (cand.title if cand else ""))
    conf = internship_confidence(title, text)
    if conf < 0.3:
        return None
    fields = parse_fields(text)
    company = (comp or (cand.company_hint if cand else "") or ats_company(url)
               or domain(url).split(".")[0].title())
    return Posting(
        company=company, role_title=title or NOT_STATED, source_type=classify(url),
        source_url=(cand.url if cand else url), search_mode=mode, apply_url=url,
        retrieved_at=now_iso(), confidence=round(conf, 2), description=text[:6000],
        all_source_urls=[u for u in dict.fromkeys([url] + ([cand.url] if cand else []))], **fields)


def _posting_from_agent(data: dict, url: str, cand: Candidate | None, mode: str) -> Posting | None:
    title = data.get("title") or ""
    if not title:
        return None
    conf = internship_confidence(title, data.get("description", ""))
    if conf < 0.3:
        return None
    desc = data.get("description") or ""
    dl = data.get("deadline") or ""
    deadline = "rolling" if "rolling" in dl.lower() else (parse_date(dl) or NOT_STATED)
    p = Posting(
        company=data.get("company") or (cand.company_hint if cand else "") or domain(url).split(".")[0].title(),
        role_title=title, source_type=classify(url), source_url=cand.url if cand else url,
        search_mode=mode, location=data.get("location") or NOT_STATED,
        work_mode=(data.get("work_mode") or NOT_STATED).lower(),
        duration=data.get("duration") or NOT_STATED, stipend=data.get("stipend") or NOT_STATED,
        eligibility=data.get("eligibility") or NOT_STATED, deadline=deadline,
        skills_required=extract_skills(desc + " " + title), apply_url=data.get("apply_url") or url,
        retrieved_at=now_iso(), confidence=round(conf * 0.9, 2), via="agent", description=desc[:6000],
        all_source_urls=[url])
    if data.get("is_closed"):
        p.status = "closed"
    return p


def extract(tf: TinyFish, candidates: list[Candidate], mode: str, max_details: int = 60,
            log=print) -> tuple[list[Posting], list[dict], list[dict]]:
    """Returns (postings, failures, coverage)."""
    postings: list[Posting] = []
    failures: list[dict] = []
    coverage: list[dict] = []
    detail_queue: list[tuple[str, Candidate]] = []
    agent_list_jobs: list[Candidate] = []

    # 1) Fetch every candidate page once (free), in batches of 10, 3 batches in parallel.
    by_url = {c.url: c for c in candidates}
    urls = list(by_url)
    batches = [urls[i:i + 10] for i in range(0, len(urls), 10)]
    fetched: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(tf.fetch, b, True): b for b in batches}
        for f in as_completed(futs):
            try:
                results, errors = f.result()
            except TinyFishError as e:
                failures += [{"source": u, "error": str(e)} for u in futs[f]]
                continue
            for r in results:
                fetched[r.get("url")] = r
            for e in errors:
                failures.append({"source": e.get("url"), "error": str(e.get("error") or e.get("status"))})
    log(f"Fetched {len(fetched)}/{len(urls)} candidate pages")

    for url, cand in by_url.items():
        res = fetched.get(url)
        cov = {"url": url, "category": cand.category, "domain": domain(url), "ok": bool(res), "found": 0}
        coverage.append(cov)
        if not res:
            continue
        text = res.get("text") or ""
        if is_detail_url(url) and len(text) > 400:
            p = _posting_from_fetch(res, cand, mode)
            if p:
                postings.append(p)
                cov["found"] = 1
            continue
        links = internship_links(res, url)
        if links:
            cov["found"] = len(links)
            detail_queue += [(l, cand) for l in links]
        elif len(text) < 600 or cand.origin == "target":
            # Script-rendered or needs filtering: worth an Agent run (budgeted).
            agent_list_jobs.append(cand)
        elif internship_confidence(res.get("title", ""), text) >= 0.5:
            p = _posting_from_fetch(res, cand, mode)
            if p:
                postings.append(p)
                cov["found"] = 1

    # 2) Agent for listing pages that Fetch could not read (target companies first).
    agent_list_jobs.sort(key=lambda c: c.origin != "target")
    agent_detail_jobs: list[tuple[str, Candidate]] = []
    with ThreadPoolExecutor(max_workers=2) as ex:
        futs = {}
        for cand in agent_list_jobs:
            goal = ("This is a company careers or jobs page. Find every currently listed internship, "
                    "trainee or apprentice position. Use the page's search box or filters for 'intern' "
                    "if available and look at up to 2 pages of results. For each, return the title, the "
                    "direct URL of the posting and its location. Do not log in, apply or submit anything. "
                    "If a login wall or CAPTCHA blocks you, stop and set blocked to true.")
            futs[ex.submit(tf.agent, cand.url, goal, AGENT_LIST_SCHEMA)] = cand
        for f in as_completed(futs):
            cand = futs[f]
            cov = next(c for c in coverage if c["url"] == cand.url)
            try:
                data = f.result()["result"]
            except BudgetExceeded:
                failures.append({"source": cand.url, "error": "Skipped: Agent budget reached"})
                continue
            except TinyFishError as e:
                failures.append({"source": cand.url, "error": str(e)})
                continue
            cov["via"] = "agent"
            if data.get("blocked"):
                failures.append({"source": cand.url, "error": "Blocked by login or CAPTCHA (not bypassed)"})
                continue
            items = data.get("postings") or []
            cov["found"] = len(items)
            for it in items:
                u = urljoin(cand.url, it.get("url") or "")
                if u.startswith("http"):
                    detail_queue.append((u, cand))
    log(f"{len(detail_queue)} posting links to read")

    # 3) Fetch posting detail pages (free).
    seen = {p.apply_url for p in postings}
    queue = [(u, c) for u, c in dict((u, c) for u, c in detail_queue).items() if u not in seen][:max_details]
    durls = [u for u, _ in queue]
    cmap = dict(queue)
    batches = [durls[i:i + 10] for i in range(0, len(durls), 10)]
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(tf.fetch, b, False): b for b in batches}
        for f in as_completed(futs):
            try:
                results, errors = f.result()
            except TinyFishError as e:
                failures += [{"source": u, "error": str(e)} for u in futs[f]]
                continue
            for r in results:
                u = r.get("url")
                if len(r.get("text") or "") < 300:
                    agent_detail_jobs.append((u, cmap.get(u)))
                    continue
                p = _posting_from_fetch(r, cmap.get(u), mode)
                if p:
                    postings.append(p)
            for e in errors:
                failures.append({"source": e.get("url"), "error": str(e.get("error") or e.get("status"))})

    # 4) Agent for script-rendered posting pages, only while budget remains.
    for u, cand in agent_detail_jobs:
        if tf.agent_runs_used >= tf.max_agent_runs:
            failures.append({"source": u, "error": "Page needs a browser; skipped (Agent budget reached)"})
            continue
        goal = ("Read this job posting. Return its title, company, location, work mode, duration, "
                "stipend or salary exactly as written, application deadline exactly as written, "
                "eligibility conditions exactly as written, a plain-text summary of responsibilities and "
                "required skills in description, the apply link, and is_closed if the page says the "
                "position is closed. Use empty strings for anything not on the page; never guess. "
                "Do not apply or log in. If blocked by login or CAPTCHA set blocked to true.")
        try:
            data = tf.agent(u, goal, AGENT_DETAIL_SCHEMA)["result"]
        except TinyFishError as e:
            failures.append({"source": u, "error": str(e)})
            continue
        if data.get("blocked"):
            failures.append({"source": u, "error": "Blocked by login or CAPTCHA (not bypassed)"})
            continue
        p = _posting_from_agent(data, u, cand, mode)
        if p:
            postings.append(p)

    return postings, failures, coverage
