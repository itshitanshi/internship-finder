"""Internship Finder UI. Run with: streamlit run app.py"""
from __future__ import annotations

import html
import time
import os

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

from finder.export import to_csv, to_ics, to_json
from finder.pipeline import run
from finder.profile import build_request
from finder.tf_client import TinyFish, TinyFishError
from ui.hero import hero_html
from ui.live import LiveBoard
from ui.webmap import SIGNALS, map_html, signal
from ui.theme import CSS

load_dotenv()
st.set_page_config(page_title="Internship Finder", layout="wide", initial_sidebar_state="collapsed")
st.markdown(CSS, unsafe_allow_html=True)

MODES = {"hybrid": "Hybrid", "discover": "Discover for me", "target": "My target companies"}
MODE_NOTES = {
    "hybrid": "Searches widely and puts your target companies first. Best coverage, the default.",
    "discover": "Searches the live web widely. Good for finding companies you hadn't heard of.",
    "target": "Checks only the companies you list. Fastest and most focused.",
}
DEFAULTS = {
    "mode": "hybrid", "targets": "", "skills": "", "roles": "", "degree": "B.Tech Information Technology",
    "grad_year": 2030, "resume": "", "locations": "", "work_mode": "any", "min_duration": 0,
    "min_stipend": 0, "domains": "", "max_agent": 5, "max_results": 30,
}

ss = st.session_state
F = ss.setdefault("form", dict(DEFAULTS))
ss.setdefault("step", 0)


def bind(name: str) -> str:
    """Keep widget values across steps: seed the widget from the saved form."""
    key = f"w_{name}"
    if key not in ss:
        ss[key] = F[name]
    return key


def save(*names: str):
    for n in names:
        if f"w_{n}" in ss:
            F[n] = ss[f"w_{n}"]


def go(step: int, names: tuple[str, ...] = ()):
    save(*names)
    ss.step = step


components.html(hero_html(), height=340)

# ---------------- step 1: search mode ----------------
if ss.step == 0:
    st.caption("Step 1 of 3")
    st.markdown("## Where should we look?")
    names = ("mode", "targets")
    mode = st.radio("Search mode", list(MODES), format_func=MODES.get, key=bind("mode"),
                    captions=[MODE_NOTES[m] for m in MODES], label_visibility="collapsed")
    if mode in {"target", "hybrid"}:
        st.text_area("Target companies, one per line. A name or a careers page link both work.",
                     key=bind("targets"), height=110,
                     placeholder="Razorpay\nhttps://boards.greenhouse.io/postman")
    st.button("Next: your skills", type="primary", on_click=go, args=(1, names))

# ---------------- step 2: profile ----------------
elif ss.step == 1:
    st.caption("Step 2 of 3")
    st.markdown("## What can you do?")
    names = ("skills", "roles", "degree", "grad_year", "resume")
    c1, c2 = st.columns(2)
    with c1:
        st.text_area("Skills", key=bind("skills"), height=96, placeholder="Python, SQL, pandas, machine learning, React")
        st.text_input("Roles you want", key=bind("roles"), placeholder="data science, software development")
    with c2:
        st.text_input("Degree", key=bind("degree"))
        st.number_input("Graduation year", 2025, 2032, key=bind("grad_year"))
    with st.expander("Paste your resume (optional). Only job-related skills are used."):
        st.text_area("Resume", key=bind("resume"), height=160, label_visibility="collapsed")
    b1, b2, _ = st.columns([1, 1.4, 4])
    b1.button("Back", on_click=go, args=(0, names))
    b2.button("Next: preferences", type="primary", on_click=go, args=(2, names))

# ---------------- step 3: preferences + run ----------------
elif ss.step == 2:
    st.caption("Step 3 of 3")
    st.markdown("## Any preferences?")
    st.caption("These change the ranking. A good role that misses a preference still shows up, lower down.")
    names = ("locations", "work_mode", "min_duration", "min_stipend", "domains", "max_agent", "max_results")
    c1, c2 = st.columns(2)
    with c1:
        st.text_input("Locations", key=bind("locations"), placeholder="Bengaluru, Chennai, remote")
        st.selectbox("Work mode", ["any", "remote", "hybrid", "on-site"], key=bind("work_mode"))
        st.text_input("Domains", key=bind("domains"), placeholder="fintech, AI, edtech")
    with c2:
        st.number_input("Shortest duration you'd take (months)", 0, 12, key=bind("min_duration"))
        st.number_input("Lowest stipend you'd take (₹ per month)", 0, 200000, step=1000, key=bind("min_stipend"))
    with st.expander("Search settings"):
        st.slider("Paid browser runs allowed", 0, 15, key=bind("max_agent"),
                  help="Search and Fetch are free within TinyFish's daily allowance. Browser runs use wallet credits.")
        st.slider("Most results to show", 10, 50, key=bind("max_results"))
    b1, b2, _ = st.columns([1, 1.4, 4])
    b1.button("Back", on_click=go, args=(1, names))
    if b2.button("Find internships", type="primary"):
        save(*names)
        if not os.getenv("TINYFISH_API_KEY"):
            st.error("No TinyFish key found. Add TINYFISH_API_KEY to the .env file in this folder, then restart the app.")
            st.stop()
        try:
            req = build_request(F["mode"], F["skills"], F["roles"], F["degree"], int(F["grad_year"]), F["resume"],
                                F["locations"], F["work_mode"], F["min_duration"], F["min_stipend"], F["domains"],
                                F["targets"], F["max_results"], F["max_agent"])
        except ValueError as e:
            st.error(f"{e}. Go back a step to fix it.")
            st.stop()
        live = LiveBoard(st.empty())
        try:
            tf = ss.get("tf") or TinyFish(max_agent_runs=F["max_agent"])
            ss["tf"] = tf
            tf.agent_runs_used = 0
            out = run(req, tf, log=live.log)
            live.finish(found=len(out["results"]), failures=len(out["failures"]))
            ss["out"] = out
            ss["you"] = req.profile.skills
            time.sleep(1.2)  # let the final crowd frame show
            ss.step = 3
            st.rerun()
        except TinyFishError as e:
            live.finish(error=str(e))
            st.error(str(e))

# ---------------- step 4: results ----------------
else:
    out = ss.get("out")
    if not out:
        ss.step = 0
        st.rerun()
    meta, results = out["meta"], out["results"]
    counts = {v: 0 for v in SIGNALS.values()}
    for p in results:
        counts[signal(p)[0]] += 1
    cells = "".join(f'<div><div class="k">{k}</div><div class="v">{v}</div></div>' for k, v in counts.items())
    cells += (f'<div><div class="k">Browser runs</div><div class="v">{meta["agent_runs_used"]}/{meta["agent_budget"]}</div></div>'
              f'<div><div class="k">Search time</div><div class="v">{meta["duration_s"]}s</div></div>')
    st.markdown(f'<div class="frame" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));'
                f'gap:.6rem">{cells}</div>', unsafe_allow_html=True)
    st.caption("Live: open and checked just now. Fading: closes within 7 days. Lost: closed. "
               "No signal: couldn't re-check the link. Click any card to open its file.")

    retrieved = meta["run_at"][11:16] + " IST" if len(meta["run_at"]) > 16 else meta["run_at"]
    components.html(map_html(results, ss.get("you", []), meta["run_at"], retrieved), height=820)

    gaps: dict[str, int] = {}
    for p in [p for p in results if p.status != "closed"][:10]:
        for s in p.missing_skills:
            gaps[s] = gaps.get(s, 0) + 1
    if gaps:
        st.markdown("### Skills that would open more doors")
        st.caption("Asked for by your top ten roles but missing from your profile. The number is how many roles ask for it.")
        chips = "".join(f"<span>{html.escape(s)} <b>{n}</b></span>"
                        for s, n in sorted(gaps.items(), key=lambda x: -x[1]))
        st.markdown(f'<div class="gap">{chips}</div>', unsafe_allow_html=True)

    st.markdown("### Take it with you")
    e1, e2, e3, e4 = st.columns(4)
    e1.download_button("CSV", to_csv(results), "internships.csv", "text/csv")
    e2.download_button("JSON", to_json(results, meta), "internships.json", "application/json")
    e3.download_button("Deadlines .ics", to_ics(results), "deadlines.ics", "text/calendar")
    e4.button("New search", type="primary", on_click=go, args=(0, ()))

    with st.expander(f"Sources checked: {len(out['coverage'])}, could not read: {len(out['failures'])}"):
        if out["coverage"]:
            st.dataframe(pd.DataFrame(out["coverage"]), width="stretch", hide_index=True)
        if out["failures"]:
            st.dataframe(pd.DataFrame(out["failures"]), width="stretch", hide_index=True)
        st.caption(f"TinyFish calls this search: {meta['tinyfish_calls']}")

st.caption("Every result is time-stamped and for information. Confirm details on the official page before you apply.")
