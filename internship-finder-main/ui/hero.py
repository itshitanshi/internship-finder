"""Hero: starfield, a wall of live-search code receding into a glowing vanishing point."""
from .theme import FONTS

STREAM = [
    'tinyfish.search("data science intern site:jobs.lever.co")',
    'fetch -> boards.greenhouse.io/postman/jobs/6104281',
    '{"role": "ML Intern", "deadline": "rolling", "stipend": "not stated"}',
    'agent.run(goal="find every internship, 2 pages max")',
    'match_score: 92   matched: python, sql   missing: spark',
    'verify -> 200 OK   status: BOARDING',
    'dedupe(internshala, careers.razorpay.com) -> 1 role, 2 links',
    'eligibility: "students graduating in 2027 or 2028"',
    'fetch -> jobs.ashbyhq.com/notion/4f2c...   via: fetch',
    'tinyfish.search("frontend intern bengaluru careers apply")',
    '{"status": "FINAL CALL", "closes_in_days": 3}',
    'blocked: login wall -> reported, not bypassed',
]


def hero_html() -> str:
    lines = "".join(f"<div>{l.replace('<', '&lt;')}</div>" for l in STREAM * 4)
    return f"""<!doctype html><html><head>
<link href="{FONTS}" rel="stylesheet">
<style>
  html,body{{margin:0;background:#05050A;overflow:hidden;height:100%}}
  .wrap{{position:relative;height:340px;overflow:hidden}}
  canvas{{position:absolute;inset:0;width:100%;height:100%}}
  .glow{{position:absolute;left:50%;top:58%;width:170px;height:92px;transform:translate(-50%,-50%) rotate(-14deg);z-index:2;
    border-radius:50%;background:radial-gradient(ellipse at center,#000 0 34%,#FF8A3D 46%,rgba(255,138,61,.25) 62%,transparent 74%);
    filter:blur(2px);opacity:.9}}
  .stream{{position:absolute;left:50%;right:0;top:0;bottom:0;perspective:380px;perspective-origin:0% 58%;overflow:hidden;
    -webkit-mask-image:linear-gradient(to right,transparent 0%,#000 22%);mask-image:linear-gradient(to right,transparent 0%,#000 22%)}}
  .plane{{position:absolute;left:0;top:-60%;width:340px;transform-origin:0% 50%;transform:rotateY(-62deg);
    font-family:'VT323',monospace;font-size:15px;line-height:1.1;color:#D6D0FF;white-space:nowrap;
    text-shadow:0 0 6px rgba(185,174,255,.6);animation:flow 40s linear infinite}}
  @keyframes flow{{from{{transform:rotateY(-62deg) translateY(0)}} to{{transform:rotateY(-62deg) translateY(-50%)}}}}
  .copy{{position:absolute;left:28px;top:34px;max-width:420px;color:#E6E2FF;font-family:'Outfit',sans-serif}}
  h1{{font-family:'Silkscreen',monospace;font-weight:400;font-size:58px;line-height:.95;margin:0 0 18px;
    letter-spacing:.01em;text-shadow:0 0 18px rgba(214,208,255,.35)}}
  p{{font-size:17px;line-height:1.55;margin:0 0 10px;color:#C9C3F0;max-width:34ch}}
  .tf{{position:absolute;left:28px;bottom:22px;font-family:'VT323',monospace;font-size:19px;color:#6E68A8}}
  @media (max-width:640px){{h1{{font-size:40px}} .stream{{opacity:.45}}}}
  @media (prefers-reduced-motion:reduce){{.plane{{animation:none}}}}
</style></head><body><div class="wrap">
<canvas id="s"></canvas><div class="glow"></div>
<div class="stream"><div class="plane">{lines}</div></div>
<div class="copy"><h1>Internship<br>Finder</h1>
<p>Open internships pulled live from company careers pages and job boards, checked and ranked against your skills.</p></div>
<div class="tf">Searching the live web with TinyFish</div>
</div>
<script>
const c=document.getElementById('s'),x=c.getContext('2d');
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
let W,H,stars=[];
function size(){{W=c.width=c.offsetWidth*devicePixelRatio;H=c.height=c.offsetHeight*devicePixelRatio;
  stars=Array.from({{length:140}},()=>({{x:Math.random()*W,y:Math.random()*H,r:Math.random()*1.4+.2,t:Math.random()*6}}));}}
function draw(t){{x.clearRect(0,0,W,H);
  for(const s of stars){{const a=.35+.35*Math.sin(t/900+s.t);x.fillStyle=`rgba(214,208,255,${{a}})`;
    x.fillRect(s.x,s.y,s.r*devicePixelRatio,s.r*devicePixelRatio);}}
  if(!reduce)requestAnimationFrame(draw);}}
size();addEventListener('resize',size);requestAnimationFrame(draw);
</script></body></html>"""
