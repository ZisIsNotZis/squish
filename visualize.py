"""Generate standalone SVGs of the actual AIGs."""
from pathlib import Path
from aig import read


def draw(src):
    g,outs = read(src)
    n = len(g.inputs)
    levels = [[*range(n+1)]]
    depth = [0]*(n+1)
    edges = []
    for i,(a,b) in enumerate(g.nodes,n+1):
        d = max(depth[a//2],depth[b//2])+1
        if d==len(levels):
            levels.append([])
        levels[d].append(i)
        depth.append(d)
        edges += [(a,i),(b,i)]
    end = len(depth)
    levels.append(list(range(end,end+len(outs))))
    edges += list(zip(outs,levels[-1]))
    w,h = max(1100,100*len(levels)),max(650,18*max(map(len,levels))+150)
    pos = {i:(65+d*(w-130)/(len(levels)-1),100+(j+.5)*(h-135)/len(level)) for d,level in enumerate(levels) for j,i in enumerate(level)}
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
           '<rect width="100%" height="100%" fill="#faf9f5"/>',
           f'<text x="32" y="38" font-size="24" fill="#162f3b">{src.parent.name} · {src.stem} · {len(g.nodes)} AND · depth {len(levels)-2}</text>',
           '<text x="32" y="65" font-size="15" fill="#425565">Blue edge = positive    ·    Orange edge = complemented    ·    Hover a gate to see its ID</text>']
    for a,i in edges:
        x,y = pos[a//2]
        u,v = pos[i]
        col = "#d45f27" if a&1 else "#226188"
        svg.append(f'<path d="M{x:.1f} {y:.1f} C{x+40:.1f} {y:.1f} {u-40:.1f} {v:.1f} {u:.1f} {v:.1f}" stroke="{col}" fill="none" opacity=".42"/>')
    for i,(x,y) in pos.items():
        label = "0" if i==0 else f"x{i-1}" if i<=n else f"y{i-end}" if i>=end else ""
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="#183943"><title>{label or "AND "+str(i)}</title></circle>')
        if label:
            svg.append(f'<text x="{x+(-36 if i<=n else 10):.1f}" y="{y+4:.1f}" font-size="13">{label}</text>')
    src.with_suffix(".svg").write_text("\n".join(svg+["</svg>"]))


if __name__=="__main__":
    for mode in ("raw","priority_sat"):
        draw(Path("results/tiny8x2")/(mode+".aag"))
