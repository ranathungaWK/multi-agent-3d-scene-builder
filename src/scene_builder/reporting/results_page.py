"""Makes report.html: a read-only page with the 3D scene, checks, images and steps. Works offline."""

from __future__ import annotations

import base64
import html
from pathlib import Path
from typing import Any

from ..contracts.check_results import CheckResult
from ..contracts.run_state import RunState


def _e(value: object) -> str:
    return html.escape(str(value), quote=True)


def _table(head: list[str], rows: list[list[str]]) -> str:
    top = "".join(f"<th>{_e(h)}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f"<div class=scroll><table><thead><tr>{top}</tr></thead><tbody>{body}</tbody></table></div>"


def _list(title: str, items: list[str]) -> str:
    return f"<h2>{_e(title)}</h2><ul>{''.join(f'<li>{_e(i)}</li>' for i in items)}</ul>" if items else ""


def write_page(
    folder: Path, state: RunState, summary: dict[str, Any], checks: list[CheckResult], trace: list[dict[str, Any]]
) -> None:
    """Every text is escaped, and the page may not load anything from the internet."""
    scene = folder / "scene.stl"
    data = base64.b64encode(scene.read_bytes()).decode() if scene.exists() else ""
    good = summary["all_checks_passed"]
    facts = [
        (f"{summary['checks_passed']} / {summary['checks_total']}", "checks passed"),
        (str(summary["model_calls"]), "model calls"),
        (f"${summary['cost_usd']:.4f}", "cost"),
        (f"{summary['seconds']:.0f} s", "time"),
        (str(summary["revision_rounds"]), "revision rounds"),
    ]
    rounds: dict[str, list[Path]] = {}
    for path in sorted((folder / "images").glob("scene_*.png")):
        rounds.setdefault(path.name[6:8], []).append(path)
    pictures = "".join(
        f"<h3>Scene version {_e(int(number))}</h3><div class=pics>"
        + "".join(
            f'<img alt="{_e(p.stem[9:].replace("_", " "))}" src="data:image/png;base64,'
            f'{base64.b64encode(p.read_bytes()).decode()}">'
            for p in paths
        )
        + "</div>"
        for number, paths in rounds.items()
    )
    conflicts = [f"{c.problem} {c.change} {c.rejected_option}" for c in state.plan.conflicts] if state.plan else []
    check_rows = [
        [f"<b class={'ok' if c.passed else 'bad'}>{'Pass' if c.passed else 'Fail'}</b>", _e(c.check.replace("_", " ")),
         _e(c.applied_to), _e(c.measured), _e(c.limit)] for c in sorted(checks, key=lambda c: c.passed)
    ]  # fmt: skip
    step_rows = [
        [_e(s.step), _e(s.agent.replace("_", " ")), _e(s.target or ""), _e(s.reason), _e(s.outcome)]
        for s in state.steps
    ]
    call_rows = [
        [_e(t["agent"].replace("_", " ")), _e(t["model"]), _e(t["reason"][:160]), _e(t["result"][:80]),
         _e(t["tokens_in"] + t["tokens_out"]), f"${t['cost_usd']:.5f}", f"{t['seconds']:.1f} s"] for t in trace
    ]  # fmt: skip
    page = _PAGE
    for key, value in {
        "@TITLE@": _e(state.prompt[:80]),
        "@PROMPT@": _e(state.prompt) + (f"<br><b>Edit:</b> {_e(state.edit_text)}" if state.edit_text else ""),
        "@VERDICT@": f"<span class={'ok' if good else 'bad'}>{'Every check passed' if good else 'Not everything passed'}"
        f"</span> <small>{_e(summary['stop_reason'])}</small>",
        "@FACTS@": "".join(f"<div><b>{_e(a)}</b><span>{_e(b)}</span></div>" for a, b in facts),
        "@NOTES@": _list("What still fails", summary["still_failing"])
        + _list("Visual remarks that were not corrected", [f"{f.object}: {f.problem}" for f in state.reported_faults])
        + _list("Contradictions in the prompt", conflicts)
        + _list("Assumptions", state.plan.assumptions if state.plan else []),
        "@CHECKS@": _table(["Result", "Check", "Applied to", "Measured", "Needs"], check_rows),
        "@STEPS@": _table(["Step", "Agent", "Target", "Reason", "Outcome"], step_rows),
        "@CALLS@": _table(["Agent", "Model", "Reason", "Result", "Tokens", "Cost", "Time"], call_rows),
        "@IMAGES@": pictures or "<p>No images.</p>",
        "@STL@": data,
    }.items():
        page = page.replace(key, value)
    (folder / "report.html").write_text(page, encoding="utf-8")


_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>@TITLE@</title><style>
:root{--bg:#f6f7f8;--card:#fff;--ink:#1c2126;--dim:#5d6771;--line:#dde1e5;--ok:#1b7a43;--bad:#b3261e;--view:#e9edf0}
@media(prefers-color-scheme:dark){:root{--bg:#15181b;--card:#1e2327;--ink:#e8ebee;--dim:#9aa5af;--line:#333a41;--ok:#6fcf97;--bad:#ff8a80;--view:#262c31}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif}
main{max-width:1100px;margin:auto;padding:24px 16px 60px}h1{font-size:22px;margin:0 0 6px;line-height:1.35}
h2{font-size:18px;margin:32px 0 10px}h3{font-size:14px;color:var(--dim);margin:16px 0 6px}small{color:var(--dim)}
.ok{color:var(--ok);font-weight:600}.bad{color:var(--bad);font-weight:600}
.facts{display:flex;flex-wrap:wrap;gap:24px;margin:16px 0}.facts b{display:block;font-size:19px}.facts span{color:var(--dim)}
canvas{width:100%;height:min(62vh,560px);background:var(--view);border-radius:8px;display:block;touch-action:none;cursor:grab}
.scroll{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:8px}
table{border-collapse:collapse;width:100%;font-size:13.5px}th,td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--dim);font-weight:600}tr:last-child td{border-bottom:0}
.pics{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:10px}.pics img{width:100%;border-radius:6px;background:#fff}
</style></head><body><main>
<h1>@PROMPT@</h1><div>@VERDICT@</div><div class=facts>@FACTS@</div>
<canvas id=c aria-label="3D view of the scene"></canvas><small>Drag to turn, scroll or pinch to zoom.</small>
@NOTES@<h2>Checks</h2>@CHECKS@<h2>What the agents did</h2>@STEPS@<h2>Images the vision model saw</h2>@IMAGES@
<h2>Every model call</h2>@CALLS@</main>
<script id=s type="text/plain">@STL@</script><script>
(()=>{const c=document.getElementById('c'),t=document.getElementById('s').textContent.trim(),g=c.getContext('webgl',{antialias:true});
if(!t||!g){c.style.display='none';return}
const b=Uint8Array.from(atob(t),x=>x.charCodeAt(0)),d=new DataView(b.buffer),n=d.getUint32(80,true),p=new Float32Array(n*9),m=new Float32Array(n*9);
let lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9];
for(let i=0;i<n;i++){const o=84+50*i,q=[];for(let k=0;k<9;k++){const v=d.getFloat32(o+12+4*k,true);p[9*i+k]=v;q.push(v);lo[k%3]=Math.min(lo[k%3],v);hi[k%3]=Math.max(hi[k%3],v)}
const u=[q[3]-q[0],q[4]-q[1],q[5]-q[2]],w=[q[6]-q[0],q[7]-q[1],q[8]-q[2]];let r=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]];const l=Math.hypot(...r)||1;for(let k=0;k<9;k++)m[9*i+k]=r[k%3]/l}
const S=(y,s)=>{const h=g.createShader(y);g.shaderSource(h,s);g.compileShader(h);return h},P=g.createProgram();
g.attachShader(P,S(g.VERTEX_SHADER,'attribute vec3 a,n;uniform vec3 o;uniform mat3 r;uniform vec3 k;varying vec3 v;void main(){vec3 q=r*(a-o);v=r*n;gl_Position=vec4(q.x*k.x,q.y*k.y,-q.z*k.z,1.);}'));
g.attachShader(P,S(g.FRAGMENT_SHADER,'precision mediump float;varying vec3 v;void main(){vec3 n=normalize(v);float l=.32+.55*max(dot(n,normalize(vec3(.4,.7,.7))),0.)+.18*max(n.z,0.);gl_FragColor=vec4(vec3(.93,.63,.36)*l,1.);}'));
g.linkProgram(P);g.useProgram(P);for(const [name,data] of [['a',p],['n',m]]){g.bindBuffer(g.ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ARRAY_BUFFER,data,g.STATIC_DRAW);const a=g.getAttribLocation(P,name);g.enableVertexAttribArray(a);g.vertexAttribPointer(a,3,g.FLOAT,false,0,0)}
g.enable(g.DEPTH_TEST);const U=x=>g.getUniformLocation(P,x),R=Math.hypot(hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2])/2;let y=-.5,e=.5,z=1;
function draw(){const w=c.clientWidth*devicePixelRatio,h=c.clientHeight*devicePixelRatio;if(c.width!=w||c.height!=h){c.width=w;c.height=h}g.viewport(0,0,w,h);g.clearColor(0,0,0,0);g.clear(16640);
const C=Math.cos(y),D=Math.sin(y),E=Math.cos(e),F=Math.sin(e),s=z/(R*1.02),f=Math.min(w,h);g.uniform3f(U('o'),(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,(lo[2]+hi[2])/2);
g.uniformMatrix3fv(U('r'),false,[C,D*F,-D*E*1,-D,C*F,-C*E,0,E,F].map(Number));g.uniform3f(U('k'),s*f/w,s*f/h,.45/R);g.drawArrays(g.TRIANGLES,0,n*3)}
const pts=new Map();let gap=0;c.onpointerdown=v=>{c.setPointerCapture(v.pointerId);pts.set(v.pointerId,[v.clientX,v.clientY]);gap=0};c.onpointerup=c.onpointercancel=v=>pts.delete(v.pointerId);
c.onpointermove=v=>{const o=pts.get(v.pointerId);if(!o)return;if(pts.size==1){y-=(v.clientX-o[0])*.01;e=Math.max(-1.5,Math.min(1.5,e+(v.clientY-o[1])*.01))}pts.set(v.pointerId,[v.clientX,v.clientY]);
if(pts.size==2){const [a,b]=[...pts.values()],l=Math.hypot(a[0]-b[0],a[1]-b[1]);if(gap)z=Math.max(.4,Math.min(8,z*l/gap));gap=l}draw()};
c.addEventListener('wheel',v=>{v.preventDefault();z=Math.max(.4,Math.min(8,z*Math.exp(-v.deltaY*.0012)));draw()},{passive:false});addEventListener('resize',draw);draw()})();
</script></body></html>
"""  # noqa: E501
