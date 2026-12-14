"""Stage 7 helpers: CSV, JSON and iCalendar export."""
from __future__ import annotations

import csv
import io
import json
import re
from datetime import datetime, timezone

from .models import Posting


def to_json(postings: list[Posting], meta: dict) -> str:
    return json.dumps({"meta": meta, "results": [p.to_dict() for p in postings]}, indent=2, ensure_ascii=False)


def to_csv(postings: list[Posting]) -> str:
    rows = [p.to_dict() for p in postings]
    if not rows:
        return ""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows:
        w.writerow({k: "; ".join(v) if isinstance(v, list) else v for k, v in r.items()})
    return buf.getvalue()


def _esc(s: str) -> str:
    return re.sub(r"([,;\\])", r"\\\1", s).replace("\n", " ")


def to_ics(postings: list[Posting]) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//internship-finder//EN"]
    for i, p in enumerate(postings):
        if not re.match(r"\d{4}-\d{2}-\d{2}$", p.deadline):
            continue
        d = p.deadline.replace("-", "")
        lines += ["BEGIN:VEVENT", f"UID:{d}-{i}@internship-finder", f"DTSTAMP:{stamp}",
                  f"DTSTART;VALUE=DATE:{d}",
                  f"SUMMARY:{_esc('Deadline: ' + p.role_title + ' @ ' + p.company)}",
                  f"DESCRIPTION:{_esc(p.apply_url)}", f"URL:{p.apply_url}", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines)
