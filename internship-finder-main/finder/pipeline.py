"""Runs the seven stages end to end."""
from __future__ import annotations

import time
from collections import Counter
from datetime import datetime

from .discover import discover
from .extract import extract
from .models import SearchRequest
from .normalize import normalise
from .rank import rank
from .tf_client import TinyFish
from .verify import verify


def run(req: SearchRequest, tf: TinyFish | None = None, log=print) -> dict:
    t0 = time.time()
    tf = tf or TinyFish(max_agent_runs=req.max_agent_runs)
    tf.max_agent_runs = req.max_agent_runs

    log("Stage 2: discovering sources")
    candidates, d_fail = discover(tf, req, log=log)
    log(f"{len(candidates)} candidate sources")

    log("Stage 3: extracting postings")
    postings, e_fail, coverage = extract(tf, candidates, req.mode, max_details=req.max_results * 2, log=log)

    log("Stage 4: normalising and de-duplicating")
    before = len(postings)
    postings = normalise(postings)

    log("Stage 5: ranking")
    postings = rank(postings, req.profile)

    log("Stage 6: verifying shortlisted links")
    postings = verify(tf, postings, top_n=min(15, req.max_results), log=log)
    postings = rank(postings, req.profile)[: req.max_results]

    cat_counts = Counter(c["category"] for c in coverage if c["ok"])
    return {
        "results": postings,
        "failures": d_fail + e_fail,
        "coverage": coverage,
        "meta": {
            "search_mode": req.mode,
            "run_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "duration_s": round(time.time() - t0, 1),
            "candidates": len(candidates),
            "postings_before_dedupe": before,
            "results": len(postings),
            "sources_by_category": dict(cat_counts),
            "tinyfish_calls": dict(tf.calls),
            "agent_runs_used": tf.agent_runs_used,
            "agent_budget": tf.max_agent_runs,
        },
    }
