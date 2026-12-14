"""Live search view: a grey crowd that lights up in blue code as roles are found, plus a running log."""
from __future__ import annotations

import html
import random
import re
from datetime import datetime

N_FIGURES = 26
CODE_LINES = ["fetch(careers) 01 match", "intern 92 python sql", "{role:'intern'} 0110", "verify 200 ok live",
              "search(lever.co) 1010", "skills+=[ml] 92 81", "deadline:'rolling'", "0101 greenhouse 1100"]

# A walking-crowd silhouette in a 40 x 100 box: head + coat
PERSON = ("M20 4a9 9 0 1 1 0 18a9 9 0 1 1 0-18z"
          "M9 26c3-2 19-2 22 0l5 34-5 1 1 39h-8l-4-33-4 33h-8l1-39-5-1z")


def _layout(seed: int = 7) -> list[tuple[float, float, float, int]]:
    rnd = random.Random(seed)
    figs = []
    for row, (y, sc, n) in enumerate([(2, 0.72, N_FIGURES // 2), (40, 1.0, N_FIGURES - N_FIGURES // 2)]):
        step = 860 / n
        for i in range(n):
            x = 10 + i * step + rnd.uniform(-5, 5) + (step / 2 if row == 0 else 0)
            figs.append((x, y + rnd.uniform(-4, 4), sc * rnd.uniform(0.9, 1.08), row))
    return figs


FIGS = _layout()
LIGHT_ORDER = random.Random(3).sample(range(len(FIGS)), len(FIGS))


def crowd_svg(lit: int, scanning: bool) -> str:
    lit_set = set(LIGHT_ORDER[:lit])
    code = "".join(
        f'<text x="0" y="{6 + i * 7}" font-size="6" font-family="monospace" fill="#9FB2FF">{CODE_LINES[i % len(CODE_LINES)]}</text>'
        for i in range(16))
    out = [f'<svg viewBox="0 0 900 148" width="100%" role="img" aria-label="{lit} roles found so far">',
           '<defs><pattern id="code" width="90" height="112" patternUnits="userSpaceOnUse">'
           f'<rect width="90" height="112" fill="#0A1240"/>{code}</pattern>'
           '<filter id="glow" x="-60%" y="-30%" width="220%" height="160%"><feGaussianBlur stdDeviation="3.2" result="b"/>'
           '<feFlood flood-color="#2F4BFF"/><feComposite in2="b" operator="in"/><feMerge><feMergeNode/><feMergeNode/>'
           '<feMergeNode in="SourceGraphic"/></feMerge></filter></defs>']
    # back row first so the front row overlaps it
    for idx in sorted(range(len(FIGS)), key=lambda k: FIGS[k][3]):
        x, y, sc, row = FIGS[idx]
        if idx in lit_set:
            out.append(f'<g class="fig lit" transform="translate({x:.1f} {y:.1f}) scale({sc:.2f})" filter="url(#glow)">'
                       f'<path d="{PERSON}" fill="url(#code)" stroke="#7F96FF" stroke-width=".6"/></g>')
        else:
            shade = "#2A2833" if row == 0 else "#3A3846"
            out.append(f'<g class="fig" transform="translate({x:.1f} {y:.1f}) scale({sc:.2f})">'
                       f'<path d="{PERSON}" fill="{shade}"/></g>')
    if scanning:
        out.append('<rect class="scan" x="0" y="0" width="70" height="150" fill="url(#sweep)"/>'
                   '<defs><linearGradient id="sweep"><stop offset="0" stop-color="#2F4BFF" stop-opacity="0"/>'
                   '<stop offset=".5" stop-color="#2F4BFF" stop-opacity=".22"/>'
                   '<stop offset="1" stop-color="#2F4BFF" stop-opacity="0"/></linearGradient></defs>')
    out.append("</svg>")
    return "".join(out)


class LiveBoard:
    def __init__(self, slot):
        self.slot = slot
        self.rows: list[tuple[str, str]] = []   # (text, state)
        self.started = datetime.now()
        self.lit = 0

    def log(self, msg: str):
        if self.rows and self.rows[-1][1] == "run":
            self.rows[-1] = (self.rows[-1][0], "done")
        stage = re.match(r"Stage \d+: (.+)", msg)
        text = stage.group(1).capitalize() if stage else re.sub(r"^Search( \(target\))?: ", "Searching: ", msg)
        self.rows.append((text, "run"))
        # Light one figure per role link found; never more than we actually have.
        m = re.match(r"(\d+) posting links", msg)
        if m:
            self.lit = min(int(m.group(1)), len(FIGS))
        self.render()

    def finish(self, found: int = 0, failures: int = 0, error: str | None = None):
        if self.rows and self.rows[-1][1] == "run":
            self.rows[-1] = (self.rows[-1][0], "fail" if error else "done")
        if error:
            self.rows.append((error, "fail"))
        else:
            self.lit = min(found, len(FIGS))
            if failures:
                self.rows.append((f"{failures} sources could not be read. They're listed under the map.", "fail"))
        self.render(final=True)

    def render(self, final: bool = False):
        secs = int((datetime.now() - self.started).total_seconds())
        word = {"done": "done", "run": "checking", "fail": "failed"}
        rows = "".join(f'<div class="row"><span class="what">{html.escape(t)}</span>'
                       f'<span class="st-{s}">{word[s]}</span></div>' for t, s in self.rows[-8:])
        head = "Search complete" if final else "Searching the live web"
        self.slot.markdown(
            f'<div class="live"><div class="head"><span>{head}</span><span>{secs}s</span></div>'
            f'<div class="crowd">{crowd_svg(self.lit, not final)}</div>'
            f'<div class="crowd-note">Each lit figure is a posting found, up to 26.</div>{rows}</div>',
            unsafe_allow_html=True)
