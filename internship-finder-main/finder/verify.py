"""Stage 6: re-open shortlisted links at run time and label open / closed / unverified."""
from __future__ import annotations

import re
from datetime import date

from .models import Posting
from .tf_client import TinyFish, TinyFishError

CLOSED = re.compile(
    r"no longer (accepting|available|open)|position (has been|is) (filled|closed)|job (is|has been) closed|"
    r"this job (has )?expired|posting (has )?expired|applications? (are|is) (now )?closed|"
    r"internship (is|has been) closed|not accepting applications|job not found|page not found",
    re.I)


def verify(tf: TinyFish, postings: list[Posting], top_n: int = 15, log=print) -> list[Posting]:
    today = date.today().isoformat()
    for p in postings:
        if re.match(r"\d{4}-\d{2}-\d{2}$", p.deadline) and p.deadline < today:
            p.status = "closed"

    shortlist = [p for p in postings if p.status != "closed"][:top_n]
    urls = [p.apply_url for p in shortlist]
    log(f"Verifying {len(urls)} shortlisted links")
    try:
        results, errors = tf.fetch(urls, use_cache=False)
    except TinyFishError as e:
        log(f"Verification failed: {e}")
        return postings
    by_url = {}
    for r in results:
        by_url[r.get("url")] = r
        if r.get("final_url"):
            by_url[r["final_url"]] = r
    failed = {e.get("url") for e in errors}
    for p in shortlist:
        r = by_url.get(p.apply_url)
        if p.apply_url in failed or r is None:
            p.status = "unverified"
            p.confidence = round(p.confidence * 0.7, 2)
            continue
        text = (r.get("title") or "") + "\n" + (r.get("text") or "")[:4000]
        if CLOSED.search(text):
            p.status = "closed"
        elif len(r.get("text") or "") > 300 or p.via == "agent":
            p.status = "open"
            p.confidence = min(1.0, round(p.confidence + 0.05, 2))
        else:
            p.status = "unverified"
    return postings
