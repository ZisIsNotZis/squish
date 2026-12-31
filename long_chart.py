#!/usr/bin/env python3
"""Render the completed periodic-Dyck scale sweep as a self-contained SVG."""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "results/long/scale.json"
OUT = ROOT / "results/long/scale.svg"
EXPECTED = [2**power for power in range(3, 15)]
WIDTH, HEIGHT = 1120, 760


def esc(value: object) -> str:
    return (str(value).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def fmt(n: float) -> str:
    return f"{n:,.0f}"


def main() -> int:
    rows = json.loads(DATA.read_text(encoding="utf-8"))
    by_tokens = {int(row["tokens"]): row for row in rows}
    missing = [n for n in EXPECTED if n not in by_tokens]
    if missing or len(rows) != len(EXPECTED):
        print(f"scale sweep incomplete ({len(rows)}/{len(EXPECTED)} entries); missing {missing}; SVG not updated")
        return 0
    rows = [by_tokens[n] for n in EXPECTED]
    for row in rows:
        front = int(row["front"])
        for name in ("sparse", "best"):
            item = row[name]
            if int(item["ands"]) != front + int(item["readout"]):
                raise ValueError(f"{row['tokens']}: {name} AND count does not equal shared front + readout")

    # Both series include the exact same front circuit at each length.
    vals = {"sparse": [int(r["sparse"]["ands"]) for r in rows],
            "best": [int(r["best"]["ands"]) for r in rows]}
    stages = json.loads((DATA.parent/'prefix.json').read_text())
    final = {r['tokens']: r['after'] for r in stages}
    vals['final'] = [final.get(n) for n in EXPECTED]
    per_token = {key: [v / int(r["tokens"]) if v is not None else None for v, r in zip(series, rows)]
                 for key, series in vals.items()}
    left, right = 92, 1062
    top1, bottom1 = 105, 420
    top2, bottom2 = 500, 655
    x = lambda n: left + (math.log2(n) - 3) / 11 * (right - left)

    def ylog(v: float, lo: float, hi: float, top: float, bottom: float) -> float:
        return bottom - (math.log10(v) - math.log10(lo)) / (math.log10(hi) - math.log10(lo)) * (bottom - top)

    all_counts = vals["sparse"] + vals["best"]
    count_lo = 10 ** math.floor(math.log10(min(all_counts)))
    count_hi = 10 ** math.ceil(math.log10(max(all_counts)))
    cost_all = [v for seq in per_token.values() for v in seq if v is not None]
    cost_lo = 10 ** math.floor(math.log10(min(cost_all)))
    cost_hi = 10 ** math.ceil(math.log10(max(cost_all)))
    colors = {"sparse": "#52677d", "best": "#d05a37", "final":"#007b67"}
    labels = {"sparse": "稀疏读出", "best": "ABC 读出优化", "final":"全图共享与前缀替换"}
    parts = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}">
<rect width="100%" height="100%" fill="#fbfaf7"/>
<style>text{{font-family:'Noto Sans CJK SC','Microsoft YaHei',sans-serif;fill:#202a35}} .muted{{fill:#66717d}} .grid{{stroke:#d9dfe3;stroke-width:1}} .axis{{stroke:#65717c;stroke-width:1.3}} .line{{fill:none;stroke-width:3.2;stroke-linejoin:round;stroke-linecap:round}} .pt{{stroke:#fbfaf7;stroke-width:2}}</style>
<text x="58" y="48" font-size="27" font-weight="700">周期 Dyck 扩展：长度与组合电路规模</text>
<text x="58" y="76" font-size="14" class="muted">位置标签按 i mod 16 周期延伸，每个位置仍使用完整因果注意力</text>
<text x="{left}" y="96" font-size="15" font-weight="700">总 AND 门数（对数坐标）</text>''']
    for decade in range(int(math.log10(count_lo)), int(math.log10(count_hi)) + 1):
        val = 10**decade
        yy = ylog(val, count_lo, count_hi, top1, bottom1)
        parts += [f'<line class="grid" x1="{left}" x2="{right}" y1="{yy:.1f}" y2="{yy:.1f}"/>',
                  f'<text x="{left-12}" y="{yy+5:.1f}" text-anchor="end" font-size="12" class="muted">{fmt(val)}</text>']
    parts += [f'<line class="axis" x1="{left}" x2="{right}" y1="{bottom1}" y2="{bottom1}"/>']
    for n in EXPECTED:
        xx = x(n)
        parts += [f'<line class="grid" x1="{xx:.1f}" x2="{xx:.1f}" y1="{top1}" y2="{bottom1}" opacity=".45"/>',
                  f'<text x="{xx:.1f}" y="{bottom1+22}" text-anchor="middle" font-size="12" class="muted">{fmt(n)}</text>']
    for key in vals:
        points = " ".join(f"{x(int(r['tokens'])):.1f},{ylog(v,count_lo,count_hi,top1,bottom1):.1f}" for r,v in zip(rows,vals[key]) if v is not None)
        parts.append(f'<polyline class="line" stroke="{colors[key]}" points="{points}"/>')
        for r,v in zip(rows,vals[key]):
            if v is None:continue
            parts.append(f'<circle class="pt" cx="{x(int(r["tokens"])):.1f}" cy="{ylog(v,count_lo,count_hi,top1,bottom1):.1f}" r="4.5" fill="{colors[key]}"/>')
    parts += [f'<text x="{left}" y="{bottom1+48}" font-size="12" class="muted">输入长度（token，对数坐标）</text>']
    for idx,key in enumerate(vals):
        xx=510+idx*182
        parts += [f'<line x1="{xx}" x2="{xx+28}" y1="{bottom1+44}" y2="{bottom1+44}" stroke="{colors[key]}" stroke-width="3"/>',
                  f'<text x="{xx+36}" y="{bottom1+49}" font-size="13">{labels[key]}</text>']

    parts.append(f'<text x="{left}" y="{top2-18}" font-size="15" font-weight="700">每 token 的 AND 门数（对数坐标）</text>')
    for decade in range(int(math.log10(cost_lo)), int(math.log10(cost_hi)) + 1):
        val=10**decade; yy=ylog(val,cost_lo,cost_hi,top2,bottom2)
        parts += [f'<line class="grid" x1="{left}" x2="{right}" y1="{yy:.1f}" y2="{yy:.1f}"/>',
                  f'<text x="{left-12}" y="{yy+5:.1f}" text-anchor="end" font-size="12" class="muted">{fmt(val)}</text>']
    parts.append(f'<line class="axis" x1="{left}" x2="{right}" y1="{bottom2}" y2="{bottom2}"/>')
    for key in vals:
        points=" ".join(f"{x(int(r['tokens'])):.1f},{ylog(v,cost_lo,cost_hi,top2,bottom2):.1f}" for r,v in zip(rows,per_token[key]) if v is not None)
        parts.append(f'<polyline class="line" stroke="{colors[key]}" points="{points}"/>')
        for r,v in zip(rows,per_token[key]):
            if v is None:continue
            parts.append(f'<circle class="pt" cx="{x(int(r["tokens"])):.1f}" cy="{ylog(v,cost_lo,cost_hi,top2,bottom2):.1f}" r="4.5" fill="{colors[key]}"/>')
    last=rows[-1]
    sparse=int(last["sparse"]["ands"]); best=final[16384]
    saving=(sparse-best)/sparse*100
    parts += [f'<text x="58" y="700" font-size="13">16,384 token：稀疏 {fmt(sparse)}（{sparse/16384:.2f}/token），全图优化后 {fmt(best)}（{best/16384:.2f}/token），降低 {saving:.2f}%</text>',
              '<text x="58" y="728" font-size="11" class="muted">灰线与橙线使用相同前端。绿线从 32 开始，32 和 64 另做整图 ABC。图示为构造上界。</text>',
              '</svg>']
    OUT.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {OUT} ({len(rows)} lengths, 8..16384 tokens)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
