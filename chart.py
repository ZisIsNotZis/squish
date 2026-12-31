# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["pillow==11.3.0"]
# ///
"""A local chart generated directly from the full-model equivalence certificate."""
import json,math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

root=Path("results/dyck16")
cert=json.loads((root/"certificate.json").read_text())
stages=cert["stages"]
winner=cert["best"]
lower=json.loads((root/"adaptive.json").read_text())["lower"]
for stage in stages.values():
    if stage["mismatches"]:
        raise ValueError(stage)
img=Image.new("RGB",(1440,900),"#f6f5ee")
draw=ImageDraw.Draw(img)
ink="#173833"
green="#006e5c"
muted="#506b65"
def label(x,y,text,size=26,color=ink,bold=False,anchor="lm"):
    weight="Bold" if bold else "Regular"
    font=ImageFont.truetype(f"/usr/share/fonts/opentype/noto/NotoSansCJK-{weight}.ttc",size,index=2)
    draw.text((x,y),text,font=font,anchor=anchor,fill=color)
label(68,62,"SQUISH   /   DYCK-1",26,green,True)
label(1370,62,"3 层 Transformer     ·     16 token",26,muted,False,"rm")
draw.line((68,102,1372,102),fill="#91aaa2",width=2)
label(68,178,f'{stages["raw"]["ands"]:,}  →  {stages[winner]["ands"]:,} 个 AND 门',64,ink,True)
label(68,256,f'全部 {stages[winner]["assignments"]:,} 个输入逐位相等，保留原模型在 {cert["task_errors"]:,} 个输入上的预测错误。',31,muted)
methods=[("raw","原始展开"),("structured","全局结构共享"),("raw_sat","直接 ABC 加 SAT"),("reverse_sat","逆序 BDD 再综合"),("control_PV10_sat","变换输出编码，保留残差"),(winner,"双输出改写与部分积复用")]
x0=475
for k in range(2,7):
    x=x0+(k-2)*173
    draw.line((x,334,x,748),fill="#ccd9d3",width=2)
    label(x,316,f'{10**k:,}',19,muted,False,"mm")
for i,(key,title) in enumerate(methods):
    y=372+i*67
    row=stages[key]
    label(68,y,title,28,ink,i==5)
    x=x0+(math.log10(row["ands"])-2)*173
    draw.rounded_rectangle((x0,y-15,x,y+15),radius=5,fill=green if i==5 else "#88a99e")
    label(x+18,y,f'{row["ands"]:,}',27,green if i==5 else ink,True)
draw.line((68,770,1372,770),fill="#91aaa2",width=2)
label(68,811,f'已证下界 {lower} 门，实测上界 {stages[winner]["ands"]:,} 门。尚未证明全局最小。',28,green,True)
label(68,858,"横轴为对数刻度。只计二输入 AND 门，反相与扇出免费。各行是独立实验分支。",22,muted)
img.save(root/"comparison.png")
