"""Quick terminal run, handy for testing: python cli.py"""
from dotenv import load_dotenv

from finder.export import to_json
from finder.pipeline import run
from finder.profile import build_request

load_dotenv()

req = build_request(
    mode="hybrid",
    skills_text="Python, SQL, pandas, machine learning",
    roles_text="data science",
    degree="B.Tech IT",
    grad_year=2030,
    locations_text="Bengaluru, remote",
    targets_text="Razorpay",
    max_results=15,
    max_agent_runs=2,
)
out = run(req)
for p in out["results"]:
    print(f"{p.match_score:>3}  {p.status:<10} {p.role_title[:50]:<50} {p.company[:20]:<20} {p.apply_url}")
print(out["meta"])
open("last_run.json", "w").write(to_json(out["results"], out["meta"]))
