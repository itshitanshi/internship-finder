"""Results as a web map: you at the centre, every internship found floating around you.

Closer = stronger match. Lines draw out from you after a short burst; click a card to open its Subject file.
"""
from __future__ import annotations

import json
import re
from datetime import date

from finder.models import NOT_STATED, Posting

from .theme import FONTS

SIGNALS = {"live": "Live", "fading": "Fading", "lost": "Lost", "none": "No signal"}


def signal(p: Posting) -> tuple[str, str]:
    """Verification status + deadline as (label, css class)."""
    if p.status == "closed":
        return "Lost", "lost"
    if p.status == "open":
        if re.match(r"\d{4}-\d{2}-\d{2}$", p.deadline):
            if 0 <= (date.fromisoformat(p.deadline) - date.today()).days <= 7:
                return "Fading", "fading"
        return "Live", "live"
    return "No signal", "none"


def _closes(deadline: str) -> str:
    if re.match(r"\d{4}-\d{2}-\d{2}$", deadline):
        return date.fromisoformat(deadline).strftime("%d %b")
    return "Rolling" if deadline == "rolling" else NOT_STATED


def map_data(results: list[Posting]) -> list[dict]:
    rows = []
    for i, p in enumerate(results, 1):
        label, cls = signal(p)
        url = p.apply_url if p.apply_url.startswith(("http://", "https://")) else ""
        rows.append({
            "id": f"R-{i:02d}", "score": p.match_score, "role": p.role_title, "company": p.company,
            "signal": label, "cls": cls,
            "fields": [
                ["Role", p.role_title], ["Company", p.company], ["Location", p.location],
                ["Work mode", p.work_mode], ["Stipend", p.stipend], ["Duration", p.duration],
                ["Closes", _closes(p.deadline)], ["Posted", p.posted_date],
                ["Source", f"{p.source_type}, read via {p.via}"],
                ["Confidence", f"{int(p.confidence * 100)}%"],
                ["Retrieved", p.retrieved_at.replace("T", " ")[:16]],
            ],
            "eligibility": p.eligibility, "matched": p.matched_skills, "missing": p.missing_skills,
            "why": p.match_rationale, "url": url,
            "links": [u for u in p.all_source_urls if u.startswith(("http://", "https://"))][:6],
        })
    return rows


def map_html(results: list[Posting], skills: list[str], run_id: str, retrieved: str) -> str:
    data = json.dumps(map_data(results)).replace("</", "<\\/")
    you = json.dumps(skills[:6]).replace("</", "<\\/")
    return f"""<!doctype html><html><head><meta charset="utf-8">
<link href="{FONTS}" rel="stylesheet">
<style>
:root{{--void:#05050A;--panel:#0A0918;--phos:#D6D0FF;--grid:#5B4FD6;--dim:#7C76B4;--line:#1A1640;
  --red:#FF3B3B;--blue:#2F4BFF;--live:#8CFFB4;--fading:#FFB547;--lost:#FF5C7A;--none:#7C76B4}}
*{{box-sizing:border-box}}
html,body{{margin:0;height:100%;background:var(--void);color:var(--phos);font-family:'Outfit',sans-serif;overflow:hidden}}
#stage{{position:absolute;inset:0;overflow:hidden;cursor:grab;
  background:radial-gradient(ellipse at 50% 50%,rgba(47,75,255,.10),transparent 60%),var(--void)}}
#stage.drag{{cursor:grabbing}}
#stars{{position:absolute;inset:0;width:100%;height:100%}}
#world{{position:absolute;left:0;top:0;transform-origin:0 0}}
svg.wires{{position:absolute;left:0;top:0;overflow:visible;pointer-events:none}}
.wire{{fill:none;stroke:rgba(255,255,255,.78);stroke-width:1.1}}
.tbox{{fill:none;stroke:var(--red);stroke-width:1}}
.tag{{font-family:'VT323',monospace;font-size:15px;fill:#fff}}
#burst{{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}}

.you{{position:absolute;width:150px;transform:translate(-50%,-11px);text-align:center;pointer-events:none}}
.core{{width:22px;height:22px;margin:0 auto 8px;border-radius:50%;background:#fff;
  box-shadow:0 0 18px 6px rgba(47,75,255,.9),0 0 50px 18px rgba(47,75,255,.35)}}
.you b,.you small{{background:rgba(5,5,10,.85);width:fit-content;margin:0 auto;padding:0 4px}}
.you b{{display:block;font-family:'Silkscreen',monospace;font-weight:400;font-size:15px;letter-spacing:.04em}}
.you small{{display:block;font-family:'VT323',monospace;font-size:16px;color:var(--dim);line-height:1.1}}

.card{{position:absolute;width:184px;height:112px;overflow:hidden;padding:9px 11px 10px;background:#0E0C22;border:1px solid #2A2560;
  text-align:left;color:var(--phos);font:inherit;cursor:pointer;transition:filter .2s,opacity .2s,border-color .2s;
  box-shadow:0 0 24px rgba(0,0,0,.6)}}
.card:hover,.card:focus-visible{{filter:none!important;opacity:1!important;border-color:#fff;outline:none;z-index:5}}
.card:focus-visible{{box-shadow:0 0 0 2px var(--live)}}
.card .hd{{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}}
.card .rid{{font-family:'VT323',monospace;font-size:15px;color:var(--dim)}}
.card .sc{{font-family:'Silkscreen',monospace;font-size:22px;line-height:1;text-shadow:0 0 10px rgba(214,208,255,.5)}}
.card .rl{{font-weight:500;font-size:14px;line-height:1.25;margin:3px 0 2px;display:-webkit-box;-webkit-line-clamp:2;
  -webkit-box-orient:vertical;overflow:hidden}}
.card .co{{font-size:12.5px;color:#A9A3DA}}
.card .sg{{font-family:'VT323',monospace;font-size:16px;margin-top:3px}}
.live{{color:var(--live)}} .fading{{color:var(--fading)}} .lost{{color:var(--lost)}} .none{{color:var(--none)}}
.card.top{{border-color:rgba(255,255,255,.7)}}

.ctl{{position:absolute;right:12px;bottom:12px;display:flex;gap:6px;z-index:10}}
.ctl button{{font-family:'Silkscreen',monospace;font-size:12px;background:rgba(10,9,24,.9);color:var(--phos);
  border:1px solid var(--grid);padding:5px 9px;cursor:pointer}}
.ctl button:focus-visible,.x:focus-visible,.go:focus-visible{{outline:2px solid var(--live);outline-offset:2px}}
.legend{{position:absolute;left:12px;bottom:12px;font-family:'VT323',monospace;font-size:16px;color:var(--dim);z-index:10;
  line-height:1.2;pointer-events:none}}
.meta{{position:absolute;left:12px;top:10px;font-family:'VT323',monospace;font-size:17px;color:var(--dim);z-index:10;pointer-events:none}}
.empty{{position:absolute;inset:0;display:grid;place-items:center;text-align:center;padding:24px;color:var(--dim);font-size:16px}}

/* Subject file */
.scrim{{position:fixed;inset:0;background:rgba(3,3,8,.55);opacity:0;pointer-events:none;transition:opacity .2s;z-index:20}}
.scrim.on{{opacity:1;pointer-events:auto}}
.file{{position:fixed;top:0;right:0;bottom:0;width:min(470px,100%);background:var(--panel);border-left:1px solid var(--grid);
  transform:translateX(102%);transition:transform .28s cubic-bezier(.2,.8,.2,1);overflow-y:auto;padding-bottom:24px;z-index:21;visibility:hidden}}
.file.on{{transform:none;visibility:visible;box-shadow:-20px 0 60px rgba(47,75,255,.18)}}
.fh{{display:flex;justify-content:space-between;align-items:center;padding:13px 18px;border-bottom:1px solid var(--grid)}}
.fh h3{{margin:0;font-family:'Silkscreen',monospace;font-weight:400;font-size:19px}}
.x{{font-family:'Silkscreen',monospace;background:none;color:var(--phos);border:1px solid var(--grid);padding:4px 10px;cursor:pointer}}
.big{{display:grid;grid-template-columns:auto 1fr;gap:16px;padding:16px 18px;border-bottom:1px solid var(--line);align-items:center}}
.big b{{font-family:'Silkscreen',monospace;font-weight:400;font-size:50px;line-height:1;text-shadow:0 0 16px rgba(214,208,255,.45)}}
.big p{{margin:0;font-size:14.5px;line-height:1.45;color:#C9C3F0}}
.kv{{display:grid;grid-template-columns:8.5rem 1fr;border-bottom:1px solid var(--line);font-family:'VT323',monospace}}
.kv div{{padding:5px 18px;font-size:19px}} .kv .k{{color:var(--dim);border-right:1px solid var(--line)}}
.kv .v{{text-align:right;overflow-wrap:anywhere}}
.sec{{padding:12px 18px 5px;color:var(--dim);font-family:'VT323',monospace;font-size:18px}}
.quote{{margin:0 18px;padding:8px 12px;border-left:2px solid var(--grid);font-size:13.5px;line-height:1.5;color:#C9C3F0}}
.chips{{padding:0 18px;display:flex;flex-wrap:wrap;gap:6px;font-family:'VT323',monospace}}
.chip{{border:1px solid currentColor;padding:0 8px;font-size:18px}}
.links{{padding:0 18px;font-size:12.5px}} .links a{{color:#B4AEE6;display:block;overflow-wrap:anywhere;margin:3px 0}}
.go{{display:block;margin:18px 18px 0;text-align:center;font-family:'Silkscreen',monospace;font-size:14px;background:var(--phos);
  color:var(--void);padding:12px;text-decoration:none}}
.note{{padding:10px 18px 0;font-size:12px;color:var(--dim)}}
@media (prefers-reduced-motion:reduce){{.file,.scrim,.card{{transition:none}}}}
</style></head><body>
<div id="stage" aria-label="Map of internships found. Closer to the centre means a stronger match.">
  <canvas id="stars"></canvas>
  <div id="world"><svg class="wires" id="wires"></svg></div>
  <canvas id="burst"></canvas>
  <div class="meta" id="meta"></div>
  <div class="legend">Closer to you = stronger match. Drag to explore, + and - to zoom.</div>
  <div class="ctl"><button id="zin" aria-label="Zoom in">+</button><button id="zout" aria-label="Zoom out">-</button>
  <button id="zre">Reset</button><button id="more" hidden></button></div>
</div>
<div class="scrim" id="scrim"></div>
<aside class="file" id="file" role="dialog" aria-modal="true" aria-labelledby="ftitle"></aside>
<script>
const DATA={data}, YOU={you}, RUN={json.dumps(run_id)}, RETRIEVED={json.dumps(retrieved)};
const $=s=>document.querySelector(s);
const el=(t,c,x)=>{{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}};
const NS='http://www.w3.org/2000/svg';
const sv=(t,a)=>{{const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);return e}};
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
let intro=!reduce;
try{{if(sessionStorage.getItem('map-'+RUN))intro=false;sessionStorage.setItem('map-'+RUN,'1')}}catch(e){{}}

const stage=$('#stage'),world=$('#world'),wires=$('#wires');
const W=stage.clientWidth,H=stage.clientHeight,CW=184,CH=112;

/* stars */
(()=>{{const c=$('#stars'),x=c.getContext('2d');c.width=W*devicePixelRatio;c.height=H*devicePixelRatio;
  for(let i=0;i<170;i++){{x.fillStyle=`rgba(214,208,255,${{Math.random()*.5+.1}})`;
    const s=(Math.random()*1.3+.3)*devicePixelRatio;x.fillRect(Math.random()*c.width,Math.random()*c.height,s,s)}}}})();

if(!DATA.length){{const e=el('div','empty','Nothing found for this search yet. Try Discover or Hybrid, or widen the roles you listed.');stage.appendChild(e)}}

/* layout + drawing. Top 12 by default so the map stays readable; "Show all" brings in the rest. */
const narrow=W<620, LIMIT=12;
const cx=W/2, cy=narrow?110:H/2, GAP=narrow?26:80;
let showAll=false, paths=[], cards=[], minX, maxX, minY, maxY;
const you=el('div','you');you.style.left=cx+'px';you.style.top=cy+'px';
you.append(el('div','core'),el('b',null,'You'),el('small',null,YOU.join('  ')||'your profile'));

function layout(n){{
  const pos=[];
  if(narrow){{for(let i=0;i<n;i++)pos.push({{x:(W-CW)/2+((i%2)?30:-30)*(W>420?1:.4),y:230+i*(CH+GAP)}});return pos}}
  let i=0,ring=0;
  while(i<n){{
    const rx=300+ring*270, ry=210+ring*180;
    const per=Math.PI*(3*(rx+ry)-Math.sqrt((3*rx+ry)*(rx+3*ry)));
    const cap=Math.max(4,Math.floor(per/(CW+GAP)));
    const k=Math.min(cap,n-i), off=-Math.PI/2+(ring%2?Math.PI/k:0);  /* outer rings sit in the gaps of inner ones */
    for(let j=0;j<k;j++,i++){{const a=off+j*2*Math.PI/k;pos.push({{x:cx+Math.cos(a)*rx-CW/2,y:cy+Math.sin(a)*ry-CH/2}})}}
    ring++;
  }}
  for(let it=0;it<80;it++)for(let a=0;a<pos.length;a++)for(let b=a+1;b<pos.length;b++){{
    const A=pos[a],B=pos[b],dx=A.x-B.x,dy=A.y-B.y,ox=CW+40-Math.abs(dx),oy=CH+40-Math.abs(dy);
    if(ox>0&&oy>0){{if(ox<oy){{const t=(dx<0?-1:1)*ox/2;A.x+=t;B.x-=t}}else{{const t=(dy<0?-1:1)*oy/2;A.y+=t;B.y-=t}}}}}}
  return pos;
}}

function render(){{
  const list=showAll?DATA:DATA.slice(0,LIMIT);
  world.querySelectorAll('.card').forEach(c=>c.remove());
  wires.innerHTML='';paths=[];cards=[];
  const pos=layout(list.length);
  const xs=pos.map(p=>p.x),ys=pos.map(p=>p.y);
  minX=Math.min(cx-80,...xs)-30;maxX=Math.max(cx+80,...xs.map(x=>x+CW))+30;
  minY=Math.min(cy-60,...ys)-40;maxY=Math.max(cy+60,...ys.map(y=>y+CH))+40;
  wires.setAttribute('width',Math.max(maxX,W));wires.setAttribute('height',Math.max(maxY,H));
  const defs=sv('defs',{{}});const mk=sv('marker',{{id:'ar',viewBox:'0 0 10 10',refX:'9',refY:'5',markerWidth:'7',markerHeight:'7',orient:'auto'}});
  mk.appendChild(sv('path',{{d:'M0,1 L9,5 L0,9',fill:'none',stroke:'#fff','stroke-width':'1.2'}}));defs.appendChild(mk);wires.appendChild(defs);
  world.appendChild(you);
  list.forEach((d,i)=>{{
    const p=pos[i],ex=p.x+CW/2,ey=p.y+(p.y+CH/2<cy?CH:0);
    const L0=Math.hypot(ex-cx,ey-cy),sx=cx+(ex-cx)/L0*14,sy=cy+(ey-cy)/L0*14;
    const mx=(cx+ex)/2,my=(cy+ey)/2,nx=-(ey-cy)/L0,ny=(ex-cx)/L0,bend=(i%2?1:-1)*L0*.16;
    const path=sv('path',{{class:'wire',d:`M${{sx}},${{sy}} Q${{mx+nx*bend}},${{my+ny*bend}} ${{ex}},${{ey}}`,'marker-end':'url(#ar)',
      opacity:(.3+.6*d.score/100).toFixed(2)}});
    wires.appendChild(path);paths.push(path);
    const g=sv('g',{{}});g.appendChild(sv('rect',{{class:'tbox',x:ex-5,y:ey-5,width:10,height:10}}));
    const below=p.y+CH/2>=cy;const tg=sv('text',{{class:'tag',x:ex+9,y:below?ey-8:ey+17}});
    tg.textContent=`x: ${{Math.round(ex)}}  y: ${{Math.round(ey)}}`;g.appendChild(tg);
    if(i<3)g.appendChild(sv('rect',{{class:'tbox',x:p.x-4,y:p.y-4,width:CW+8,height:CH+8}}));
    if(i>=8){{g.style.opacity=0;g.dataset.hide='1'}}
    wires.appendChild(g);
    const c=el('button','card'+(i===0?' top':''));c.style.left=p.x+'px';c.style.top=p.y+'px';
    const blur=d.score>=65?0:d.score>=45?.5:1;c.style.filter=blur?`blur(${{blur}}px)`:'';c.style.opacity=(.6+.4*d.score/100).toFixed(2);
    const hd=el('div','hd');hd.append(el('span','rid',d.id),el('span','sc',d.score));
    c.append(hd,el('div','rl',d.role),el('div','co',d.company),el('div','sg '+d.cls,d.signal));
    c.setAttribute('aria-label',`${{d.role}} at ${{d.company}}, match ${{d.score}}, ${{d.signal}}. Open file`);
    c.onclick=()=>openFile(d,c);world.appendChild(c);cards.push([c,g]);
    if(g.dataset.hide){{const sh=()=>g.style.opacity=1,hh=()=>g.style.opacity=0;
      c.addEventListener('mouseenter',sh);c.addEventListener('mouseleave',hh);c.addEventListener('focus',sh);c.addEventListener('blur',hh)}}
  }});
  const more=$('#more');
  if(DATA.length>LIMIT){{more.hidden=false;more.textContent=showAll?`Show top ${{LIMIT}}`:`Show all ${{DATA.length}}`}}
  $('#meta').textContent=`Retrieved ${{RETRIEVED}}   showing ${{list.length}} of ${{DATA.length}} roles`;
  fit();
}}

/* pan and zoom */
let s=1,tx=0,ty=0;
function fit(){{const bw=maxX-minX,bh=maxY-minY;s=Math.max(.6,Math.min(1,W/bw,(H-60)/bh));if(narrow)s=1;
  tx=narrow?0:W/2-cx*s;ty=narrow?0:H/2-cy*s;apply()}}
function apply(){{world.style.transform=`translate(${{tx}}px,${{ty}}px) scale(${{s}})`}}
function zoom(f){{const ox=W/2,oy=H/2;tx=ox-(ox-tx)*f;ty=oy-(oy-ty)*f;s*=f;apply()}}
$('#zin').onclick=()=>zoom(1.2);$('#zout').onclick=()=>zoom(1/1.2);$('#zre').onclick=fit;
$('#more').onclick=()=>{{showAll=!showAll;render()}};
let drag=null;
stage.addEventListener('pointerdown',e=>{{if(e.target.closest('.card,.ctl'))return;drag={{x:e.clientX-tx,y:e.clientY-ty}};stage.classList.add('drag')}});
addEventListener('pointermove',e=>{{if(!drag)return;tx=e.clientX-drag.x;ty=e.clientY-drag.y;apply()}});
addEventListener('pointerup',()=>{{drag=null;stage.classList.remove('drag')}});
stage.addEventListener('wheel',e=>{{if(!e.ctrlKey){{if(narrow){{e.preventDefault();ty-=e.deltaY;apply()}}return}}e.preventDefault();zoom(e.deltaY<0?1.1:1/1.1)}},{{passive:false}});
if(DATA.length)render();

/* intro: your profile bursts into fragments, then wires draw out and cards land, best match first */
function build(){{
  paths.forEach((p,i)=>{{const L=p.getTotalLength();p.style.strokeDasharray=L;p.style.strokeDashoffset=L;
    p.style.transition=`stroke-dashoffset .9s cubic-bezier(.3,.7,.2,1) ${{i*55}}ms`;requestAnimationFrame(()=>p.style.strokeDashoffset=0)}});
  cards.forEach(([c,g],i)=>{{const f=c.style.filter,o=c.style.opacity;c.style.opacity=0;g.style.opacity=0;
    c.style.transition='opacity .4s';g.style.transition='opacity .4s';
    setTimeout(()=>{{c.style.opacity=o;if(!g.dataset.hide)g.style.opacity=1;setTimeout(()=>c.style.transition='',450)}},600+i*55)}});
}}
function burst(done){{
  const c=$('#burst'),x=c.getContext('2d');c.width=W*devicePixelRatio;c.height=H*devicePixelRatio;x.scale(devicePixelRatio,devicePixelRatio);
  const ox=cx*s+tx,oy=cy*s+ty,cols=['#FFFFFF','#D6D0FF','#2F4BFF','#7F96FF','#8CFFB4','#FFB547'];
  const P=Array.from({{length:260}},()=>{{const a=Math.random()*Math.PI*2,v=2+Math.random()*9;
    return {{x:ox,y:oy,vx:Math.cos(a)*v*1.5,vy:Math.sin(a)*v,w:2+Math.random()*16,h:1+Math.random()*4,c:cols[Math.random()*cols.length|0],l:1}}}});
  let f=0;(function tick(){{x.fillStyle='rgba(5,5,10,.28)';x.fillRect(0,0,W,H);
    for(const p of P){{p.x+=p.vx;p.y+=p.vy;p.vx*=.96;p.vy*=.96;p.l-=.018;x.globalAlpha=Math.max(p.l,0);x.fillStyle=p.c;x.fillRect(p.x,p.y,p.w,p.h)}}
    x.globalAlpha=1;if(++f<62)requestAnimationFrame(tick);else{{x.clearRect(0,0,W,H);done()}}}})();
}}
if(intro){{world.style.opacity=0;burst(()=>{{world.style.transition='opacity .3s';world.style.opacity=1;build()}})}}

/* Subject file */
let last=null;
function openFile(d,card){{last=card;const f=$('#file');f.innerHTML='';
  const h=el('div','fh');const t=el('h3',null,'Subject '+d.id);t.id='ftitle';const x=el('button','x','Close');x.onclick=closeFile;
  h.append(t,x);f.appendChild(h);
  const big=el('div','big');big.append(el('b',null,d.score));const p=el('p');p.append(el('span',d.cls,d.signal));
  p.append(document.createTextNode('. '+d.why));big.appendChild(p);f.appendChild(big);
  for(const [k,v] of d.fields){{const kv=el('div','kv');kv.append(el('div','k',k),el('div','v',v));f.appendChild(kv)}}
  f.appendChild(el('div','sec','Eligibility, as written'));f.appendChild(el('div','quote',d.eligibility));
  f.appendChild(el('div','sec','Skills you have'));const m=el('div','chips live');
  (d.matched.length?d.matched:['none listed']).forEach(s=>m.appendChild(el('span','chip',s)));f.appendChild(m);
  f.appendChild(el('div','sec','Skills to pick up'));const g=el('div','chips fading');
  (d.missing.length?d.missing:['none']).forEach(s=>g.appendChild(el('span','chip',s)));f.appendChild(g);
  if(d.links.length){{f.appendChild(el('div','sec','Found at'));const l=el('div','links');
    d.links.forEach(u=>{{const a=el('a',null,u);a.href=u;a.target='_blank';a.rel='noopener';l.appendChild(a)}});f.appendChild(l)}}
  if(d.url){{const a=el('a','go','Open posting');a.href=d.url;a.target='_blank';a.rel='noopener';f.appendChild(a)}}
  f.appendChild(el('div','note','Confirm details on the official page before applying.'));
  f.classList.add('on');$('#scrim').classList.add('on');f.scrollTop=0;x.focus()}}
function closeFile(){{$('#file').classList.remove('on');$('#scrim').classList.remove('on');if(last)last.focus()}}
$('#scrim').onclick=closeFile;addEventListener('keydown',e=>{{if(e.key==='Escape')closeFile()}});
</script></body></html>"""


def map_height(n: int, narrow_hint: bool = False) -> int:
    return 720
