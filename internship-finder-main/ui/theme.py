"""Global look: void black, violet phosphor, pixel display type, grid lines with corner nodes."""

PALETTE = {
    "void": "#05050A",
    "panel": "#0C0B18",
    "phosphor": "#D6D0FF",
    "grid": "#5B4FD6",
    "dim": "#6E68A8",
    "boarding": "#8CFFB4",
    "final": "#FFB547",
    "departed": "#FF5C7A",
}

FONTS = ("https://fonts.googleapis.com/css2?family=Silkscreen:wght@400;700"
         "&family=VT323&family=Outfit:wght@300;400;500;600&display=swap")

CSS = f"""
<style>
@import url('{FONTS}');

:root {{
  --void: {PALETTE['void']}; --panel: {PALETTE['panel']}; --phos: {PALETTE['phosphor']};
  --grid: {PALETTE['grid']}; --dim: {PALETTE['dim']};
  --boarding: {PALETTE['boarding']}; --final: {PALETTE['final']}; --departed: {PALETTE['departed']};
}}

html, body, .stApp, [data-testid="stAppViewContainer"] {{
  background: var(--void);
  font-family: 'Outfit', system-ui, sans-serif;
  color: var(--phos);
}}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stSidebar"], [data-testid="collapsedControl"] {{ display: none; }}
.block-container {{ max-width: 1120px; padding-top: 1.2rem; padding-bottom: 4rem; }}

/* faint scanlines over the whole app */
.stApp::after {{
  content: ""; position: fixed; inset: 0; pointer-events: none; z-index: 999;
  background: repeating-linear-gradient(to bottom, rgba(214,208,255,0.025) 0 1px, transparent 1px 3px);
}}

h1, h2, h3 {{ font-family: 'Silkscreen', monospace !important; font-weight: 400 !important;
  color: var(--phos) !important; letter-spacing: 0.02em; text-shadow: 0 0 12px rgba(185,174,255,.35); }}
h2 {{ font-size: 1.35rem !important; }}
h3 {{ font-size: 1.05rem !important; }}
p, li, label, .stMarkdown {{ font-size: 0.98rem; line-height: 1.55; }}
[data-testid="stCaptionContainer"], .stCaption {{ color: var(--dim) !important; }}

/* inputs: dark wells with a violet hairline */
.stTextInput input, .stTextArea textarea, .stNumberInput input,
[data-baseweb="select"] > div {{
  background: var(--panel) !important; border: 1px solid #2B2660 !important;
  border-radius: 2px !important; color: var(--phos) !important;
  font-family: 'Outfit', sans-serif !important;
}}
.stTextInput input:focus, .stTextArea textarea:focus, .stNumberInput input:focus {{
  border-color: var(--grid) !important; box-shadow: 0 0 0 1px var(--grid), 0 0 18px rgba(91,79,214,.35) !important;
}}
.stTextInput label, .stTextArea label, .stNumberInput label, .stSelectbox label,
.stSlider label, .stRadio label {{ color: #B8B2E8 !important; }}

/* buttons: pixel type, bracket corners */
.stButton > button, .stDownloadButton > button {{
  font-family: 'Silkscreen', monospace !important; font-size: 0.85rem !important;
  background: transparent !important; color: var(--phos) !important;
  border: 1px solid var(--grid) !important; border-radius: 0 !important;
  padding: 0.55rem 1.2rem !important; transition: background .15s, box-shadow .15s;
}}
.stButton > button:hover, .stDownloadButton > button:hover {{
  background: rgba(91,79,214,.18) !important; box-shadow: 0 0 16px rgba(91,79,214,.45) !important;
}}
.stButton > button:focus-visible, .stDownloadButton > button:focus-visible {{
  outline: 2px solid var(--boarding) !important; outline-offset: 2px;
}}
.stButton > button[kind="primary"] {{
  background: var(--phos) !important; color: var(--void) !important; border-color: var(--phos) !important;
  box-shadow: 0 0 22px rgba(214,208,255,.35) !important;
}}
.stButton > button[kind="primary"]:hover {{ background: #FFFFFF !important; }}

/* radio as route cards */
.stRadio [role="radiogroup"] {{ gap: 0.6rem; }}
.stRadio [role="radiogroup"] > label {{
  border: 1px solid #2B2660; padding: 0.7rem 0.9rem; background: var(--panel); width: 100%;
}}
.stRadio [role="radiogroup"] > label:has(input:checked) {{
  border-color: var(--phos); box-shadow: inset 0 0 0 1px var(--phos), 0 0 18px rgba(185,174,255,.25);
}}

[data-testid="stExpander"] {{ border: 1px solid #2B2660 !important; border-radius: 0 !important; background: var(--panel); }}
[data-testid="stExpander"] summary {{ font-family: 'Outfit', sans-serif; }}
.stSlider [data-baseweb="slider"] div[role="slider"] {{ background: var(--phos) !important; border-radius: 0 !important; }}
[data-testid="stAlert"] {{ border-radius: 0 !important; background: var(--panel) !important; border: 1px solid #2B2660; }}

/* framed panel with dot nodes on the corners, after the dossier reference */
.frame {{ position: relative; border: 1px solid var(--grid); padding: 1rem 1.2rem; margin: 0.6rem 0 1rem;
  background: rgba(12,11,24,.7); }}
.frame::before, .frame::after {{ content: ""; position: absolute; width: 5px; height: 5px;
  background: var(--phos); box-shadow: 0 0 6px var(--phos); }}
.frame::before {{ top: -3px; left: -3px; }}
.frame::after {{ bottom: -3px; right: -3px; }}
.frame .k {{ font-family: 'VT323', monospace; font-size: 1.15rem; color: var(--dim); }}
.frame .v {{ font-family: 'VT323', monospace; font-size: 1.5rem; color: var(--phos);
  text-shadow: 0 0 8px rgba(185,174,255,.5); }}

/* live search board */
.live {{ border: 1px solid var(--grid); background: #07061A; font-family: 'VT323', monospace; }}
.live .head {{ display: flex; justify-content: space-between; padding: 0.5rem 0.9rem; font-size: 1.3rem;
  border-bottom: 1px solid var(--grid); color: var(--phos); }}
.live .crowd {{ padding: 0.6rem 0.9rem 0; border-bottom: 1px solid #16133A; }}
.live .crowd-note {{ padding: 0.3rem 0.9rem; color: var(--dim); font-size: 1.1rem; border-bottom: 1px solid #16133A; }}
.live .fig.lit {{ animation: lightup .7s ease-out; }}
.live .scan {{ animation: sweep 2.4s linear infinite; }}
@keyframes lightup {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
@keyframes sweep {{ from {{ transform: translateX(-80px); }} to {{ transform: translateX(900px); }} }}
.live .row {{ display: grid; grid-template-columns: 1fr 7rem; gap: 0.8rem; padding: 0.22rem 0.9rem;
  font-size: 1.2rem; border-bottom: 1px solid #16133A; color: #BDB6F2; }}
.live .row .what {{ overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }}
.live .st-done {{ color: var(--boarding); text-align: right; }}
.live .st-run {{ color: var(--final); text-align: right; animation: blink 1s steps(2) infinite; }}
.live .st-fail {{ color: var(--departed); text-align: right; }}
@keyframes blink {{ 50% {{ opacity: .25; }} }}

.gap {{ font-family: 'VT323', monospace; font-size: 1.3rem; line-height: 1.6; }}
.gap span {{ display: inline-block; border: 1px solid #2B2660; padding: 0 .5rem; margin: 0 .35rem .35rem 0; }}
.gap b {{ color: var(--final); font-weight: 400; }}

@media (prefers-reduced-motion: reduce) {{
  .live .st-run, .live .scan, .live .fig.lit {{ animation: none; }}
  .stButton > button {{ transition: none; }}
}}
</style>
"""
