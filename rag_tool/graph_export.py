"""Export the full knowledge dependency graph as JSON, Mermaid, or standalone interactive HTML."""

from __future__ import annotations

import json
import re
from typing import Any

from .storage import SQLiteIndexStore

_DOMAIN_COLORS: dict[str, str] = {
    "atlas": "#334155",
    "ai-llm": "#6366f1",
    "systems-compilers": "#0ea5e9",
    "network-data": "#14b8a6",
    "security-trust": "#ef4444",
    "distributed-web3": "#f97316",
    "finance-markets": "#eab308",
    "energy-industry": "#22c55e",
    "software-engineering": "#ec4899",
    "math-stats-decisions": "#a855f7",
}


def build_graph_payload(
    store: SQLiteIndexStore,
    *,
    stage: int | None = None,
    domain: str | None = None,
    include_related: bool = True,
) -> dict[str, Any]:
    """Build deterministic nodes & edges dictionary from the SQLite index."""
    docs = store.list_documents(stage=stage, domain=domain)
    allowed = {str(d["doc_id"]) for d in docs}
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []
    seen_edges: set[tuple[str, str, str]] = set()

    for d in docs:
        did = str(d["doc_id"])
        dom = str(d["domain"])
        nodes.append(
            {
                "id": did,
                "title": str(d["title"]),
                "rel_path": str(d["rel_path"]),
                "stage": int(d["stage"]),
                "domain": dom,
                "color": _DOMAIN_COLORS.get(dom, "#64748b"),
                "summary": str(d["summary"]),
                "tags": list(d["tags"]),
                "chunk_count": int(d["chunk_count"]),
                "prerequisites": list(d["prerequisites"]),
                "related": list(d["related"]),
            }
        )
        for pre in d["prerequisites"]:
            pre_id = str(pre)
            if pre_id in allowed and (pre_id, did, "prerequisite") not in seen_edges:
                seen_edges.add((pre_id, did, "prerequisite"))
                edges.append({"source": pre_id, "target": did, "type": "prerequisite"})
        if include_related:
            for rel in d["related"]:
                rel_id = str(rel)
                if rel_id in allowed:
                    pair = tuple(sorted((did, rel_id)))
                    key = (pair[0], pair[1], "related")
                    if key not in seen_edges:
                        seen_edges.add(key)
                        edges.append({"source": pair[0], "target": pair[1], "type": "related"})

    return {
        "node_count": len(nodes),
        "edge_count": len(edges),
        "domains": sorted({n["domain"] for n in nodes}),
        "nodes": nodes,
        "edges": edges,
    }


def export_graph_mermaid(payload: dict[str, Any]) -> str:
    """Render a filtered graph payload as safe Mermaid flowchart LR."""
    lines = ["flowchart LR"]
    safe_ids: dict[str, str] = {}
    used: set[str] = set()

    def _sid(did: str) -> str:
        if did in safe_ids:
            return safe_ids[did]
        base = "g_" + (re.sub(r"[^a-zA-Z0-9_]", "_", did) or "n")
        cand = base
        idx = 2
        while cand in used:
            cand = f"{base}_{idx}"
            idx += 1
        safe_ids[did] = cand
        used.add(cand)
        return cand

    def _esc(raw: str) -> str:
        return (
            raw.replace("&", "&amp;")
            .replace('"', "'")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("#", "&#35;")
        )

    for n in payload["nodes"]:
        short = n["title"] if len(n["title"]) <= 22 else n["title"][:21] + "…"
        lines.append(f'    {_sid(n["id"])}["{_esc(n["id"])}<br/>{_esc(short)}"]')
    for e in payload["edges"]:
        arrow = "-->" if e["type"] == "prerequisite" else "-.->"
        lines.append(f'    {_sid(e["source"])} {arrow} {_sid(e["target"])}')
    return "\n".join(lines)


def export_graph_html(payload: dict[str, Any]) -> str:
    """Render a zero-dependency, offline interactive Canvas knowledge graph HTML page."""
    safe_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>个人计算机与现代技术体系知识图谱</title>
<style>
  :root {{ --bg: #0f172a; --panel: #1e293b; --text: #e2e8f0; --muted: #94a3b8; --border: #334155; --accent: #38bdf8; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: var(--bg); color: var(--text); display: flex; height: 100vh; overflow: hidden; }}
  #sidebar {{ width: 340px; background: var(--panel); border-right: 1px solid var(--border); padding: 16px; display: flex; flex-direction: column; gap: 12px; overflow-y: auto; }}
  h1 {{ font-size: 16px; margin: 0; color: #f8fafc; }}
  .meta {{ font-size: 12px; color: var(--muted); }}
  input, select {{ width: 100%; padding: 8px 10px; border-radius: 6px; border: 1px solid var(--border); background: #0f172a; color: var(--text); font-size: 13px; }}
  .legend {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .pill {{ display: inline-flex; align-items: center; gap: 5px; font-size: 11px; padding: 3px 8px; border-radius: 999px; background: #0f172a; border: 1px solid var(--border); cursor: pointer; }}
  .dot {{ width: 8px; height: 8px; border-radius: 50%; display: inline-block; }}
  #detail {{ border-top: 1px solid var(--border); padding-top: 12px; font-size: 13px; line-height: 1.55; }}
  #detail h2 {{ font-size: 14px; margin: 0 0 6px; color: var(--accent); }}
  .tags {{ display: flex; flex-wrap: wrap; gap: 4px; margin: 8px 0; }}
  .tag {{ font-size: 11px; padding: 2px 6px; border-radius: 4px; background: #0f172a; color: #cbd5e1; }}
  #stage {{ flex: 1; position: relative; }}
  canvas {{ width: 100%; height: 100%; display: block; cursor: grab; }}
  canvas:active {{ cursor: grabbing; }}
  .hint {{ position: absolute; bottom: 12px; right: 16px; font-size: 12px; color: var(--muted); background: rgba(15,23,42,.85); padding: 6px 10px; border-radius: 6px; border: 1px solid var(--border); }}
</style>
</head>
<body>
<aside id="sidebar">
  <div>
    <h1>知识库全景依赖图谱</h1>
    <div class="meta" id="stats"></div>
  </div>
  <input id="search" type="search" placeholder="搜索文档 ID / 标题 / 标签 / 摘要..." />
  <select id="domainFilter"><option value="">全部领域</option></select>
  <label style="font-size:12px;color:var(--muted);display:flex;align-items:center;gap:6px;">
    <input id="toggleRelated" type="checkbox" style="width:auto;" /> 显示横向 related 虚线边
  </label>
  <div class="legend" id="legend"></div>
  <div id="detail">
    <h2>点击任意节点查看详情</h2>
    <p class="meta">实线箭头表示前置依赖（prerequisites），拖动节点可调整布局，滚轮缩放画面。</p>
  </div>
</aside>
<main id="stage">
  <canvas id="graph"></canvas>
  <div class="hint">滚轮缩放 · 拖拽画布/节点 · 点击高亮上下游</div>
</main>
<script>
const DATA = {safe_json};
const canvas = document.getElementById("graph");
const ctx = canvas.getContext("2d");
const statsEl = document.getElementById("stats");
const searchEl = document.getElementById("search");
const domainEl = document.getElementById("domainFilter");
const toggleRelatedEl = document.getElementById("toggleRelated");
const legendEl = document.getElementById("legend");
const detailEl = document.getElementById("detail");

statsEl.textContent = `文档节点 ${{DATA.node_count}} 篇 · 依赖关系 ${{DATA.edge_count}} 条 · 领域 ${{DATA.domains.length}} 个`;

const domainColor = {{}};
DATA.nodes.forEach(n => {{ domainColor[n.domain] = n.color; }});
DATA.domains.forEach(d => {{
  const opt = document.createElement("option");
  opt.value = d; opt.textContent = d; domainEl.appendChild(opt);
  const pill = document.createElement("span");
  pill.className = "pill";
  pill.innerHTML = `<span class="dot" style="background:${{domainColor[d]}}"></span>${{d}}`;
  pill.onclick = () => {{ domainEl.value = (domainEl.value === d ? "" : d); render(); }};
  legendEl.appendChild(pill);
}});

// Deterministic radial layout grouped by domain
const byDomain = {{}};
DATA.nodes.forEach(n => {{ (byDomain[n.domain] = byDomain[n.domain] || []).push(n); }});
const domList = Object.keys(byDomain);
const nodeMap = {{}};
domList.forEach((d, di) => {{
  const angle = (di / Math.max(1, domList.length)) * Math.PI * 2;
  const cx = Math.cos(angle) * 290;
  const cy = Math.sin(angle) * 290;
  const group = byDomain[d];
  group.forEach((n, ni) => {{
    const a2 = (ni / Math.max(1, group.length)) * Math.PI * 2;
    const r2 = 45 + Math.min(110, group.length * 9);
    n.x = cx + Math.cos(a2) * r2;
    n.y = cy + Math.sin(a2) * r2;
    n.vx = 0; n.vy = 0;
    nodeMap[n.id] = n;
  }});
}});

// Lightweight 160-step spring relaxation
const preEdges = DATA.edges.filter(e => e.type === "prerequisite");
for (let step = 0; step < 160; step++) {{
  for (let i = 0; i < DATA.nodes.length; i++) {{
    for (let j = i + 1; j < DATA.nodes.length; j++) {{
      const a = DATA.nodes[i], b = DATA.nodes[j];
      let dx = b.x - a.x, dy = b.y - a.y;
      let dist = Math.hypot(dx, dy) || 1;
      let rep = 1800 / (dist * dist);
      let fx = (dx / dist) * rep, fy = (dy / dist) * rep;
      a.vx -= fx; a.vy -= fy; b.vx += fx; b.vy += fy;
    }}
  }}
  preEdges.forEach(e => {{
    const s = nodeMap[e.source], t = nodeMap[e.target];
    if (!s || !t) return;
    let dx = t.x - s.x, dy = t.y - s.y, dist = Math.hypot(dx, dy) || 1;
    let f = (dist - 120) * 0.015;
    s.vx += (dx / dist) * f; s.vy += (dy / dist) * f;
    t.vx -= (dx / dist) * f; t.vy -= (dy / dist) * f;
  }});
  DATA.nodes.forEach(n => {{
    n.vx *= 0.78; n.vy *= 0.78;
    n.x += Math.max(-18, Math.min(18, n.vx));
    n.y += Math.max(-18, Math.min(18, n.vy));
  }});
}}

let camX = 0, camY = 0, zoom = 0.85;
let selectedId = null, draggingNode = null, panning = false, lastX = 0, lastY = 0;

function resize() {{
  canvas.width = canvas.clientWidth * devicePixelRatio;
  canvas.height = canvas.clientHeight * devicePixelRatio;
  render();
}}
window.addEventListener("resize", resize);

function screenToWorld(sx, sy) {{
  return {{
    x: (sx - canvas.clientWidth / 2) / zoom - camX,
    y: (sy - canvas.clientHeight / 2) / zoom - camY,
  }};
}}

function matchesFilter(n) {{
  const d = domainEl.value;
  if (d && n.domain !== d) return false;
  const q = searchEl.value.trim().toLowerCase();
  if (!q) return true;
  return (n.id + " " + n.title + " " + n.summary + " " + n.tags.join(" ")).toLowerCase().includes(q);
}}

function showDetail(n) {{
  if (!n) return;
  const tagsHtml = n.tags.slice(0, 12).map(t => `<span class="tag">${{t}}</span>`).join("");
  detailEl.innerHTML = `
    <h2>${{n.title}}</h2>
    <div class="meta"><b>ID:</b> ${{n.id}} · <b>领域:</b> ${{n.domain}} · <b>分块:</b> ${{n.chunk_count}}</div>
    <div class="meta"><b>文件:</b> <code>knowledge/${{n.rel_path}}</code></div>
    <p>${{n.summary || "无摘要"}}</p>
    <div class="tags">${{tagsHtml}}</div>
    <div class="meta"><b>前置依赖:</b> ${{n.prerequisites.join(", ") || "无"}}</div>
    <div class="meta" style="margin-top:4px;"><b>横向关联:</b> ${{n.related.slice(0, 10).join(", ") || "无"}}</div>
  `;
}}

function render() {{
  const dpr = devicePixelRatio || 1;
  ctx.save();
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, canvas.clientWidth, canvas.clientHeight);
  ctx.translate(canvas.clientWidth / 2, canvas.clientHeight / 2);
  ctx.scale(zoom, zoom);
  ctx.translate(camX, camY);

  const visible = new Set(DATA.nodes.filter(matchesFilter).map(n => n.id));
  const neighbors = new Set();
  if (selectedId) {{
    neighbors.add(selectedId);
    DATA.edges.forEach(e => {{
      if (e.source === selectedId) neighbors.add(e.target);
      if (e.target === selectedId) neighbors.add(e.source);
    }});
  }}

  const showRelated = toggleRelatedEl.checked;
  DATA.edges.forEach(e => {{
    if (e.type === "related" && !showRelated) return;
    if (!visible.has(e.source) || !visible.has(e.target)) return;
    const s = nodeMap[e.source], t = nodeMap[e.target];
    const focus = !selectedId || (e.source === selectedId || e.target === selectedId);
    ctx.beginPath();
    ctx.setLineDash(e.type === "related" ? [4, 4] : []);
    ctx.strokeStyle = focus ? (e.type === "prerequisite" ? "rgba(148,163,184,0.65)" : "rgba(56,189,248,0.35)") : "rgba(71,85,105,0.12)";
    ctx.lineWidth = focus ? 1.4 : 0.7;
    ctx.moveTo(s.x, s.y); ctx.lineTo(t.x, t.y); ctx.stroke();
  }});
  ctx.setLineDash([]);

  DATA.nodes.forEach(n => {{
    if (!visible.has(n.id)) return;
    const active = !selectedId || neighbors.has(n.id);
    const isSel = n.id === selectedId;
    const r = isSel ? 11 : (n.id.endsWith("-index") || n.domain === "atlas" ? 9 : 6.5);
    ctx.beginPath();
    ctx.arc(n.x, n.y, r, 0, Math.PI * 2);
    ctx.fillStyle = n.color;
    ctx.globalAlpha = active ? 1.0 : 0.2;
    ctx.fill();
    if (isSel) {{ ctx.lineWidth = 2.5; ctx.strokeStyle = "#f8fafc"; ctx.stroke(); }}
    ctx.fillStyle = "#e2e8f0";
    ctx.font = `${{isSel ? "600 12px" : "10px"}} sans-serif`;
    ctx.fillText(n.id, n.x + r + 4, n.y + 3);
    ctx.globalAlpha = 1.0;
  }});
  ctx.restore();
}}

canvas.addEventListener("mousedown", e => {{
  const p = screenToWorld(e.offsetX, e.offsetY);
  const hit = DATA.nodes.find(n => matchesFilter(n) && Math.hypot(n.x - p.x, n.y - p.y) <= 13);
  lastX = e.clientX; lastY = e.clientY;
  if (hit) {{
    selectedId = hit.id;
    draggingNode = hit;
    showDetail(hit);
    render();
  }} else {{
    panning = true;
  }}
}});
window.addEventListener("mousemove", e => {{
  if (draggingNode) {{
    draggingNode.x += (e.clientX - lastX) / zoom;
    draggingNode.y += (e.clientY - lastY) / zoom;
    lastX = e.clientX; lastY = e.clientY;
    render();
  }} else if (panning) {{
    camX += (e.clientX - lastX) / zoom;
    camY += (e.clientY - lastY) / zoom;
    lastX = e.clientX; lastY = e.clientY;
    render();
  }}
}});
window.addEventListener("mouseup", () => {{ draggingNode = null; panning = false; }});
canvas.addEventListener("wheel", e => {{
  e.preventDefault();
  zoom = Math.max(0.25, Math.min(3.5, zoom * (e.deltaY < 0 ? 1.12 : 0.89)));
  render();
}}, {{ passive: false }});
searchEl.addEventListener("input", render);
domainEl.addEventListener("change", render);
toggleRelatedEl.addEventListener("change", render);
resize();
</script>
</body>
</html>
"""
