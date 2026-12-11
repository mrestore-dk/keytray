"""Batterirapport: læser battery_log.csv og laver en selvstændig HTML-side med grafer.

Ingen eksterne biblioteker eller CDN'er, så rapporten virker offline.
"""
from __future__ import annotations

import csv
import html
import json
import time
from datetime import datetime
from pathlib import Path

TEXT = {
    "da": {
        "title": "Batterirapport", "generated": "Opdateret {t}",
        "level": "Batteriniveau", "charging": "Lader", "profile": "Profil",
        "now": "Nu", "avg_drain": "Gns. forbrug", "per_hour": "%/time", "runtime": "Fuld opladning holder",
        "swaps": "Batteriskift", "charges": "Opladninger", "samples": "Målinger",
        "profile_time": "Tid pr. profil", "hours": "t", "days": "Dage", "no_data":
        "Ingen data endnu. KeyTray logger batteriet hvert minut, mens musen er forbundet.",
        "r24": "24 t", "r7": "7 dage", "r30": "30 dage", "rall": "Alt",
        "daily": "Brugt batteri pr. dag", "unknown": "ukendt", "csv": "Rådata: battery_log.csv",
        "dist_today": "Distance i dag", "clicks_today": "Klik i dag", "dist_total": "Distance i alt",
        "dist_daily": "Distance og klik pr. dag", "clicks": "klik",
        "sessions": "Seneste spilsessioner", "game": "Spil", "started": "Start", "duration": "Varighed",
        "battery_used": "Batteri", "distance": "Distance", "min": "min",
    },
    "en": {
        "title": "Battery report", "generated": "Updated {t}",
        "level": "Battery level", "charging": "Charging", "profile": "Profile",
        "now": "Now", "avg_drain": "Avg. drain", "per_hour": "%/hour", "runtime": "Full charge lasts",
        "swaps": "Battery swaps", "charges": "Charges", "samples": "Samples",
        "profile_time": "Time per profile", "hours": "h", "days": "Days", "no_data":
        "No data yet. KeyTray logs the battery every minute while the mouse is connected.",
        "r24": "24 h", "r7": "7 days", "r30": "30 days", "rall": "All",
        "daily": "Battery used per day", "unknown": "unknown", "csv": "Raw data: battery_log.csv",
        "dist_today": "Distance today", "clicks_today": "Clicks today", "dist_total": "Total distance",
        "dist_daily": "Distance and clicks per day", "clicks": "clicks",
        "sessions": "Recent game sessions", "game": "Game", "started": "Started", "duration": "Duration",
        "battery_used": "Battery", "distance": "Distance", "min": "min",
    },
}


def read_csv(path: Path) -> list[dict]:
    rows = []
    if not path.exists():
        return rows
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                ts = time.mktime(time.strptime(r["timestamp"], "%Y-%m-%d %H:%M:%S"))
                rows.append({"t": ts, "b": int(r["battery"]), "c": r["charging"] == "1",
                             "p": int(r["profile"]) if r.get("profile") else None})
            except (KeyError, ValueError):
                continue
    rows.sort(key=lambda r: r["t"])
    return rows


def analyse(rows: list[dict], gap: float = 900) -> dict:
    """Forbrug, batteriskift, opladninger, tid pr. profil og forbrug pr. dag."""
    drop_total = hours_total = 0.0
    swaps = charges = 0
    prof_time: dict[str, float] = {}
    daily: dict[str, float] = {}
    for a, b in zip(rows, rows[1:]):
        dt = b["t"] - a["t"]
        if dt <= 0 or dt > gap:
            continue
        key = str(a["p"]) if a["p"] else "?"
        prof_time[key] = prof_time.get(key, 0) + dt / 3600
        if b["c"] and not a["c"]:
            charges += 1
        if not a["c"] and not b["c"]:
            if b["b"] > a["b"] + 5:
                swaps += 1  # niveauet hoppede op uden opladning: batteriet er skiftet
            elif b["b"] <= a["b"]:
                drop_total += a["b"] - b["b"]
                hours_total += dt / 3600
                day = datetime.fromtimestamp(b["t"]).strftime("%Y-%m-%d")
                daily[day] = daily.get(day, 0) + (a["b"] - b["b"])
    rate = drop_total / hours_total if hours_total >= 0.5 and drop_total >= 2 else None
    return {"rate": rate, "runtime": 100 / rate if rate else None, "swaps": swaps, "charges": charges,
            "profile_time": dict(sorted(prof_time.items())), "daily": dict(sorted(daily.items())[-14:])}


def _dist(inches: float) -> str:
    m = inches * 0.0254
    return f"{m / 1000:.2f} km" if m >= 1000 else f"{m:.0f} m"


def build_report(csv_path: Path, out_path: Path, lang: str = "en", app: str = "KeyTray",
                 author: str = "mrestore", device: str = "Keychron G6 HE", usage: dict | None = None,
                 sessions: list | None = None, profile_names: dict | None = None,
                 profile_colors: dict | None = None) -> Path:
    tx = TEXT.get(lang, TEXT["en"])
    rows = read_csv(csv_path)
    st = analyse(rows)
    last = rows[-1] if rows else None
    unit = tx["hours"]

    def fmt_h(h):
        if h is None:
            return tx["unknown"]
        hh, mm = divmod(int(round(h * 60)), 60)
        return f"{hh} {unit} {mm:02d} min" if hh else f"{mm} min"

    cards = [
        (tx["now"], f"{last['b']}%" + (" ⚡" if last and last["c"] else "") if last else "–"),
        (tx["avg_drain"], f"{st['rate']:.1f} {tx['per_hour']}" if st["rate"] else tx["unknown"]),
        (tx["runtime"], fmt_h(st["runtime"])),
        (tx["swaps"], str(st["swaps"])),
        (tx["charges"], str(st["charges"])),
        (tx["samples"], f"{len(rows):,}".replace(",", ".")),
    ]
    usage = usage or {}
    if usage:
        today = usage.get(datetime.now().strftime("%Y-%m-%d"), {})
        clicks = sum(today.get(k, 0) for k in ("left", "right", "other"))
        cards += [(tx["dist_today"], _dist(today.get("inches", 0))),
                  (tx["clicks_today"], f"{clicks:,}".replace(",", ".")),
                  (tx["dist_total"], _dist(sum(d.get("inches", 0) for d in usage.values())))]
    udaily = {k: {"m": round(v.get("inches", 0) * 0.0254), "c": v.get("left", 0) + v.get("right", 0) + v.get("other", 0)}
              for k, v in sorted(usage.items())[-14:]}
    data = [[int(r["t"]), r["b"], 1 if r["c"] else 0, r["p"] or 0] for r in rows]
    page = TEMPLATE
    repl = {
        "__LANG__": lang, "__TITLE__": html.escape(f"{app} · {tx['title']}"),
        "__H1__": html.escape(tx["title"]), "__SUB__": html.escape(f"{device} · " + tx["generated"].format(
            t=datetime.now().strftime("%d-%m-%Y %H:%M"))),
        "__AUTHOR__": html.escape(f"{app} by {author}"),
        "__CARDS__": "".join(f'<div class="card"><div class="k">{html.escape(k)}</div>'
                             f'<div class="v">{html.escape(v)}</div></div>' for k, v in cards),
        "__DATA__": json.dumps(data), "__PROF__": json.dumps(st["profile_time"]),
        "__DAILY__": json.dumps(st["daily"]), "__TX__": json.dumps(tx), "__USAGE__": json.dumps(udaily),
        "__SESS__": json.dumps(sessions or []), "__PNAMES__": json.dumps(profile_names or {}),
        "__PCOLORS__": json.dumps(profile_colors or {}),
    }
    for k, v in repl.items():
        page = page.replace(k, v)
    out_path.write_text(page, encoding="utf-8")
    return out_path


TEMPLATE = r"""<!DOCTYPE html>
<html lang="__LANG__"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
:root{--bg:#0f0d1c;--panel:#1a1730;--line:#2c2850;--txt:#ecebf5;--mut:#9c97c0;--acc:#8b6cf2;--ok:#4cc86e;--warn:#f0be3c;--bad:#eb4646;--chg:#4cc86e38}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 20% 0%,#2d2560 0%,var(--bg) 55%);color:var(--txt);
font-family:"Segoe UI",Inter,system-ui,sans-serif;min-height:100vh}
.wrap{max-width:1100px;margin:0 auto;padding:32px 24px 48px}
header{display:flex;align-items:center;gap:14px;margin-bottom:24px}
.logo{width:44px;height:44px;border-radius:11px;background:linear-gradient(180deg,#7c5ce6,#4634aa);display:flex;align-items:center;justify-content:center}
h1{font-size:24px;margin:0}.sub{color:var(--mut);font-size:13px;margin-top:2px}
.author{margin-left:auto;color:var(--mut);font-size:12px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:20px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.card .k{color:var(--mut);font-size:12px}.card .v{font-size:22px;font-weight:600;margin-top:6px}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px 18px 12px;margin-bottom:20px}
.ph{display:flex;align-items:center;margin-bottom:10px}.ph h2{font-size:15px;margin:0}
.rng{margin-left:auto;display:flex;gap:4px}
.rng button{background:transparent;border:1px solid var(--line);color:var(--mut);border-radius:8px;padding:5px 11px;font:inherit;font-size:12px;cursor:pointer}
.rng button.on{background:var(--acc);border-color:var(--acc);color:#fff}
svg{width:100%;display:block;overflow:visible}
.grid line{stroke:var(--line)}.ax text{fill:var(--mut);font-size:11px}
.tip{position:fixed;pointer-events:none;background:#272341;border:1px solid #3d3770;border-radius:8px;padding:8px 10px;font-size:12px;display:none;white-space:nowrap;box-shadow:0 8px 20px #0008}
.legend{display:flex;gap:16px;color:var(--mut);font-size:12px;margin-top:6px;flex-wrap:wrap}
.legend i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-2px}
html[data-theme=light]{--bg:#F2F0F8;--panel:#FFFFFF;--line:#DDD6EC;--txt:#1F1A2E;--mut:#686180;--chg:#169A7F2e}
html[data-theme=light] body{background:#F2F0F8}
html[data-theme=light] .tip{background:#FFFFFF;border-color:#DDD6EC;color:#1F1A2E;box-shadow:0 8px 20px #2a1f5a22}
html[data-theme=light] .rng button.on{color:#fff}
.two{display:grid;grid-template-columns:1fr 1fr;gap:20px}@media(max-width:800px){.two{grid-template-columns:1fr}}
.empty{color:var(--mut);padding:40px;text-align:center}
footer{color:var(--mut);font-size:12px;text-align:center;margin-top:8px}
</style></head><body><div class="wrap">
<header><div class="logo"><svg width="22" height="26" viewBox="0 0 22 26" fill="none" stroke="#fff" stroke-width="2.4"><rect x="2" y="1.5" width="18" height="23" rx="9"/><path d="M11 2v8"/></svg></div>
<div><h1>__H1__</h1><div class="sub">__SUB__</div></div><div class="author">__AUTHOR__</div></header>
<div class="cards">__CARDS__</div>
<div class="panel"><div class="ph"><h2 id="lvlTitle"></h2><div class="rng" id="rng"></div></div>
<svg id="chart" viewBox="0 0 1000 300" preserveAspectRatio="none" style="height:300px"></svg>
<svg id="pstrip" viewBox="0 0 1000 14" preserveAspectRatio="none" style="height:14px;margin-top:6px"></svg>
<div class="legend" id="legend"></div></div>
<div class="two">
<div class="panel"><div class="ph"><h2 id="dTitle"></h2></div><svg id="daily" viewBox="0 0 500 220" style="height:220px"></svg></div>
<div class="panel"><div class="ph"><h2 id="pTitle"></h2></div><div id="ptime"></div></div>
</div>
<div class="panel" id="usagePanel" style="display:none"><div class="ph"><h2 id="uTitle"></h2></div>
<svg id="udaily" viewBox="0 0 1000 220" style="height:220px"></svg></div>
<div class="panel" id="sessPanel" style="display:none"><div class="ph"><h2 id="sTitle"></h2></div><table id="sessTable" style="width:100%;border-collapse:collapse;font-size:13px"></table></div>
<footer id="foot"></footer></div><div class="tip" id="tip"></div>
<script>
const D=__DATA__, PT=__PROF__, DY=__DAILY__, TX=__TX__, UD=__USAGE__, SS=__SESS__, PN=__PNAMES__, PCOL=__PCOLORS__;
const PC0=["#5ca8f2","#4cc8c0","#f0be3c","#eb7a46","#e65ca8","#6ca8f2","#a8e05c","#c0c0c0"];
const PC=PC0.map((c,i)=>PCOL[String(i+1)]||c), pname=p=>PN[String(p)]||(TX.profile+" "+p);
const $=id=>document.getElementById(id), NS="http://www.w3.org/2000/svg";
const el=(t,a,p)=>{const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);p&&p.appendChild(e);return e};
const col=b=>b>=50?"#4cc86e":b>=20?"#f0be3c":"#eb4646";
$("lvlTitle").textContent=TX.level;$("dTitle").textContent=TX.daily;$("pTitle").textContent=TX.profile_time;$("foot").textContent=TX.csv;
if(!D.length){$("chart").outerHTML='<div class="empty">'+TX.no_data+'</div>';$("pstrip").remove()}
const ranges=[["r24",864e2],["r7",6048e2],["r30",2592e3],["rall",0]];let cur=D.length&&D[D.length-1][0]-D[0][0]>864e2*2?"r7":"r24";
ranges.forEach(([k,s])=>{const b=document.createElement("button");b.textContent=TX[k];b.onclick=()=>{cur=k;draw()};b.dataset.k=k;$("rng").appendChild(b)});
function fmt(t,long){const d=new Date(t*1e3),p=n=>String(n).padStart(2,"0");return long?`${p(d.getDate())}-${p(d.getMonth()+1)} ${p(d.getHours())}:${p(d.getMinutes())}`:`${p(d.getHours())}:${p(d.getMinutes())}`}
function draw(){if(!D.length)return;[...$("rng").children].forEach(b=>b.classList.toggle("on",b.dataset.k==cur));
 const span=ranges.find(r=>r[0]==cur)[1],tEnd=D[D.length-1][0],tStart=span?tEnd-span:D[0][0];
 const pts=D.filter(r=>r[0]>=tStart);const svg=$("chart");svg.innerHTML="";const W=1000,H=300,L=34,B=22,T=8;
 const x=t=>L+(t-tStart)/Math.max(1,tEnd-tStart)*(W-L-6),y=b=>T+(100-b)/100*(H-T-B);
 const g=el("g",{class:"grid"},svg),ax=el("g",{class:"ax"},svg);
 [0,20,50,100].forEach(v=>{el("line",{x1:L,x2:W,y1:y(v),y2:y(v),"stroke-dasharray":v%100?"3 4":""},g);const t=el("text",{x:L-8,y:y(v)+4,"text-anchor":"end"},ax);t.textContent=v+"%"});
 const n=6;for(let i=0;i<=n;i++){const t=tStart+(tEnd-tStart)*i/n,tx=el("text",{x:x(t),y:H-4,"text-anchor":i==0?"start":i==n?"end":"middle"},ax);tx.textContent=fmt(t,span==0||span>864e2)}
 const gap=900;let segs=[],s=[];pts.forEach((r,i)=>{if(i&&r[0]-pts[i-1][0]>gap){segs.push(s);s=[]}s.push(r)});s.length&&segs.push(s);
 // ladeperioder
 for(let i=0;i<pts.length;i++){if(!pts[i][2])continue;let j=i;while(j+1<pts.length&&pts[j+1][2]&&pts[j+1][0]-pts[j][0]<=gap)j++;
  el("rect",{x:x(pts[i][0]),y:T,width:Math.max(2,x(pts[j][0])-x(pts[i][0])),height:H-T-B,fill:"var(--chg)"},svg);i=j}
 const defs=el("defs",{},svg),gr=el("linearGradient",{id:"fill",x1:0,y1:0,x2:0,y2:1},defs);
 el("stop",{offset:"0%","stop-color":"#8b6cf2","stop-opacity":.35},gr);el("stop",{offset:"100%","stop-color":"#8b6cf2","stop-opacity":0},gr);
 segs.forEach(sg0=>{const sg=sg0.filter((r,i)=>i==0||i==sg0.length-1||r[1]!=sg0[i-1][1]);if(sg.length<2)return;const d=sg.map((r,i)=>(i?"L":"M")+x(r[0]).toFixed(1)+","+y(r[1]).toFixed(1)).join("");
  el("path",{d:d+`L${x(sg[sg.length-1][0])},${y(0)}L${x(sg[0][0])},${y(0)}Z`,fill:"url(#fill)"},svg);
  el("path",{d,fill:"none",stroke:"#c4b2ff","stroke-width":2.2,"stroke-linejoin":"round","vector-effect":"non-scaling-stroke"},svg)});
 const last=pts[pts.length-1];el("circle",{cx:x(last[0]),cy:y(last[1]),r:4.5,fill:col(last[1]),stroke:"#fff","stroke-width":1.5},svg);
 // profilstribe
 const ps=$("pstrip");ps.innerHTML="";for(let i=0;i<pts.length-1;i++){if(pts[i+1][0]-pts[i][0]>gap||!pts[i][3])continue;
  el("rect",{x:x(pts[i][0]),y:0,width:Math.max(.5,x(pts[i+1][0])-x(pts[i][0])+.5),height:14,fill:PC[(pts[i][3]-1)%8]},ps)}
 // hover
 const cross=el("line",{y1:T,y2:H-B,style:"stroke:var(--mut)",display:"none"},svg),dot=el("circle",{r:4,style:"fill:var(--txt)",display:"none"},svg);
 svg.onmousemove=e=>{const rc=svg.getBoundingClientRect(),vx=(e.clientX-rc.left)/rc.width*W,t=tStart+(vx-L)/(W-L-6)*(tEnd-tStart);
  let best=pts[0];for(const r of pts)if(Math.abs(r[0]-t)<Math.abs(best[0]-t))best=r;
  cross.setAttribute("x1",x(best[0]));cross.setAttribute("x2",x(best[0]));cross.setAttribute("display","");
  dot.setAttribute("cx",x(best[0]));dot.setAttribute("cy",y(best[1]));dot.setAttribute("display","");
  const tp=$("tip");tp.style.display="block";tp.style.left=e.clientX+14+"px";tp.style.top=e.clientY-10+"px";
  tp.innerHTML=`<b>${best[1]}%</b>${best[2]?" ⚡ "+TX.charging:""}<br>${fmt(best[0],1)}${best[3]?", "+pname(best[3]):""}`};
 svg.onmouseleave=()=>{$("tip").style.display="none";cross.setAttribute("display","none");dot.setAttribute("display","none")};
 const used=[...new Set(pts.map(r=>r[3]).filter(Boolean))].sort();
 $("legend").innerHTML=`<span><i style="background:#c4b2ff"></i>${TX.level}</span><span><i style="background:#4cc86e66"></i>${TX.charging}</span>`+
  used.map(p=>`<span><i style="background:${PC[(p-1)%8]}"></i>${pname(p)}</span>`).join("")}
function daily(){const svg=$("daily"),k=Object.keys(DY);if(!k.length){svg.outerHTML='<div class="empty">–</div>';return}
 const W=500,H=220,B=24,T=16,mx=Math.max(...Object.values(DY),10),bw=(W-20)/k.length;
 k.forEach((d,i)=>{const v=DY[d],h=(H-B-T)*v/mx,xx=10+i*bw+bw*.15;
  el("rect",{x:xx,y:H-B-h,width:bw*.7,height:h,rx:4,fill:"#8b6cf2"},svg);
  const t=el("text",{x:xx+bw*.35,y:H-B-h-5,"text-anchor":"middle",style:"fill:var(--txt)","font-size":11},svg);t.textContent=Math.round(v)+"%";
  const l=el("text",{x:xx+bw*.35,y:H-6,"text-anchor":"middle",style:"fill:var(--mut)","font-size":10},svg);l.textContent=d.slice(8)+"/"+d.slice(5,7)})}
function ptime(){const k=Object.keys(PT),box=$("ptime");if(!k.length){box.innerHTML='<div class="empty">–</div>';return}
 const mx=Math.max(...Object.values(PT));box.innerHTML=k.map(p=>{const v=PT[p],c=p=="?"?"#666":PC[(+p-1)%8];
 return `<div style="display:flex;align-items:center;gap:10px;margin:10px 0"><div style="width:110px;color:var(--mut);font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${p=="?"?"?":pname(p)}</div>
 <div style="flex:1;background:var(--line);border-radius:6px;height:22px"><div style="width:${Math.max(2,v/mx*100)}%;height:100%;background:${c};border-radius:6px"></div></div>
 <div style="width:70px;text-align:right;font-size:13px">${v.toFixed(1)} ${TX.hours}</div></div>`}).join("")}
function usage(){const k=Object.keys(UD);if(!k.length)return;$("usagePanel").style.display="";$("uTitle").textContent=TX.dist_daily;
 const svg=$("udaily"),W=1000,H=220,B=24,T=18,mx=Math.max(...k.map(d=>UD[d].m),10),bw=(W-20)/k.length;
 k.forEach((d,i)=>{const v=UD[d],h=(H-B-T)*v.m/mx,xx=10+i*bw+bw*.2;
  el("rect",{x:xx,y:H-B-h,width:bw*.6,height:h,rx:4,fill:"#4cc8c0"},svg);
  const t=el("text",{x:xx+bw*.3,y:H-B-h-5,"text-anchor":"middle",style:"fill:var(--txt)","font-size":11},svg);
  t.textContent=(v.m>=1000?(v.m/1000).toFixed(1)+" km":v.m+" m")+" · "+v.c.toLocaleString()+" "+TX.clicks;
  const l=el("text",{x:xx+bw*.3,y:H-6,"text-anchor":"middle",style:"fill:var(--mut)","font-size":10},svg);l.textContent=d.slice(8)+"/"+d.slice(5,7)})}
function sess(){if(!SS.length)return;$("sessPanel").style.display="";$("sTitle").textContent=TX.sessions;
 const th=s=>`<th style="text-align:left;color:var(--mut);font-weight:500;padding:8px 6px;border-bottom:1px solid var(--line)">${s}</th>`,
  td=s=>`<td style="padding:8px 6px;border-bottom:1px solid var(--line)">${s}</td>`;
 const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
 $("sessTable").innerHTML="<tr>"+[TX.game,TX.started,TX.duration,TX.battery_used,TX.distance,TX.clicks].map(th).join("")+"</tr>"+
  SS.map(s=>"<tr>"+[esc(s.game.replace(/\.exe$/i,"")),esc(s.start),s.minutes+" "+TX.min,s.drain+"%",(s.meters>=1000?(s.meters/1000).toFixed(2)+" km":s.meters+" m"),s.clicks.toLocaleString()].map(td).join("")+"</tr>").join("")}
draw();daily();ptime();usage();sess();
</script></body></html>
"""
