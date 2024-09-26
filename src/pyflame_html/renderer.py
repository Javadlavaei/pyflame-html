from __future__ import annotations

import html
import json

from pyflame_html.collector import ProfileSummary


def render_text_table(
    summary: ProfileSummary,
    *,
    top: int = 20,
    sort_by: str = "cum",
) -> str:
    if sort_by == "self":
        rows = sorted(summary.stats, key=lambda s: s.total_ms, reverse=True)[:top]
    else:
        rows = sorted(summary.stats, key=lambda s: s.cumulative_ms, reverse=True)[:top]

    header = f"Profile: {summary.target} | {summary.total_calls} calls | {summary.total_ms:.2f} ms"
    lines = [
        header,
        f"{'CALLS':>9s}  {'SELF (ms)':>10s}  {'CUM (ms)':>10s}  FUNCTION",
        "-" * 72,
    ]
    for s in rows:
        lines.append(f"{s.calls:>9d}  {s.total_ms:>10.2f}  {s.cumulative_ms:>10.2f}  {s.label}")
    return "\n".join(lines)


def render_flamegraph_html(summary: ProfileSummary, *, title: str | None = None) -> str:
    page_title = html.escape(title or f"Flamegraph — {summary.target}")
    tree_json = json.dumps(summary.tree.to_dict()).replace("</", "<\\/")
    meta_text = html.escape(
        f"{summary.target} · {summary.total_calls:,} calls · {summary.total_ms:.2f} ms"
    )
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title}</title>
<style>
  :root {{ color-scheme: dark; font-family: ui-sans-serif, system-ui, -apple-system, sans-serif; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: #0b1120; color: #e2e8f0; }}
  header {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 12px;
    padding: 12px 16px; background: #111827; border-bottom: 1px solid #1f2937;
  }}
  header h1 {{ margin: 0; font-size: 15px; font-weight: 600; }}
  .meta {{ font-size: 12px; color: #94a3b8; }}
  .controls {{ margin-left: auto; display: flex; gap: 8px; align-items: center; }}
  input {{
    padding: 6px 10px; border-radius: 6px; border: 1px solid #334155;
    background: #0f172a; color: #f1f5f9; font-size: 12px; width: 220px;
  }}
  button {{
    padding: 6px 10px; border-radius: 6px; border: 1px solid #334155;
    background: #1e293b; color: #e2e8f0; font-size: 12px; cursor: pointer;
  }}
  button:hover {{ border-color: #f97316; }}
  #container {{ padding: 14px 16px; overflow-x: auto; }}
  svg {{ display: block; width: 100%; }}
  rect.frame {{ stroke: #0b1120; stroke-width: 0.7; cursor: pointer; }}
  rect.frame:hover {{ opacity: 0.88; stroke: #f8fafc; stroke-width: 1; }}
  text.label {{ font-size: 11px; fill: #0f172a; font-family: ui-monospace, SFMono-Regular, monospace; pointer-events: none; }}
  #tooltip {{
    position: fixed; pointer-events: none; display: none;
    background: #0f172a; border: 1px solid #334155; border-radius: 6px;
    padding: 6px 10px; font-size: 11px; color: #f8fafc; max-width: 420px;
    box-shadow: 0 8px 24px rgba(0,0,0,0.45);
  }}
  #bar {{
    padding: 8px 16px; font-size: 12px; color: #94a3b8;
    border-top: 1px solid #1f2937; min-height: 32px;
  }}
</style>
</head>
<body>
<header>
  <h1>{page_title}</h1>
  <span class="meta">{meta_text}</span>
  <div class="controls">
    <input id="search" type="search" placeholder="Highlight function...">
    <button id="resetBtn">Reset zoom</button>
  </div>
</header>
<div id="container"><svg id="chart"></svg></div>
<div id="bar">Click any frame to zoom. Hover for timing details.</div>
<div id="tooltip"></div>
<script>
const ROOT = {tree_json};
const ROW_H = 22;
const svg = document.getElementById("chart");
const tooltip = document.getElementById("tooltip");
const bar = document.getElementById("bar");
const searchEl = document.getElementById("search");
const resetBtn = document.getElementById("resetBtn");
const NS = "http://www.w3.org/2000/svg";

let zoomed = ROOT;

function colorFor(name, highlighted) {{
  if (highlighted) return "#a855f7";
  let h = 0;
  for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) | 0;
  const hue = 12 + (Math.abs(h) % 38);
  const sat = 78 + (Math.abs(h >> 4) % 16);
  const light = 54 + (Math.abs(h >> 8) % 14);
  return `hsl(${{hue}}, ${{sat}}%, ${{light}}%)`;
}}

function maxDepth(node) {{
  if (!node.children || !node.children.length) return 1;
  return 1 + Math.max(...node.children.map(maxDepth));
}}

function render() {{
  const width = Math.max(960, document.getElementById("container").clientWidth - 32);
  const depth = maxDepth(zoomed);
  const height = depth * ROW_H + 8;
  svg.setAttribute("viewBox", `0 0 ${{width}} ${{height}}`);
  svg.setAttribute("height", String(height));
  svg.innerHTML = "";

  const total = zoomed.value_ms || 1;
  const query = searchEl.value.trim().toLowerCase();

  function draw(node, x, w, level) {{
    if (w < 1.2) return;
    const y = (depth - 1 - level) * ROW_H + 4;
    const hit = query && `${{node.name}} ${{node.filename}}`.toLowerCase().includes(query);
    const rect = document.createElementNS(NS, "rect");
    rect.setAttribute("class", "frame");
    rect.setAttribute("x", x.toFixed(2));
    rect.setAttribute("y", y.toFixed(2));
    rect.setAttribute("width", Math.max(0.8, w).toFixed(2));
    rect.setAttribute("height", String(ROW_H - 1));
    rect.setAttribute("rx", "2");
    rect.setAttribute("fill", colorFor(node.name, hit));

    const pct = ((node.value_ms / (ROOT.value_ms || 1)) * 100).toFixed(1);
    const loc = node.filename ? `${{node.filename}}:${{node.lineno}}` : "root";
    rect.addEventListener("mousemove", (e) => {{
      tooltip.style.display = "block";
      tooltip.style.left = `${{Math.min(window.innerWidth - 340, e.clientX + 12)}}px`;
      tooltip.style.top = `${{e.clientY + 12}}px`;
      tooltip.textContent = `${{node.name}} (${{loc}}) — ${{node.value_ms.toFixed(2)}} ms (${{pct}}%)`;
      bar.textContent = `${{node.name}} · ${{loc}} · ${{node.value_ms.toFixed(2)}} ms (${{pct}}% of total)`;
    }});
    rect.addEventListener("mouseleave", () => {{ tooltip.style.display = "none"; }});
    rect.addEventListener("click", () => {{
      zoomed = node;
      render();
    }});
    svg.appendChild(rect);

    if (w > 46) {{
      const text = document.createElementNS(NS, "text");
      text.setAttribute("class", "label");
      text.setAttribute("x", (x + 4).toFixed(2));
      text.setAttribute("y", (y + ROW_H - 7).toFixed(2));
      const maxChars = Math.floor((w - 8) / 6.7);
      const label = node.name.length > maxChars ? node.name.slice(0, maxChars - 1) + "…" : node.name;
      text.textContent = label;
      svg.appendChild(text);
    }}

    let cx = x;
    for (const child of node.children || []) {{
      const cw = (child.value_ms / total) * width * (w / width);
      draw(child, cx, cw, level + 1);
      cx += cw;
    }}
  }}

  draw(zoomed, 0, width, 0);
}}

searchEl.addEventListener("input", render);
resetBtn.addEventListener("click", () => {{ zoomed = ROOT; render(); }});
window.addEventListener("resize", render);
render();
</script>
</body>
</html>
'''
