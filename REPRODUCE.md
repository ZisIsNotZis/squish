# 复验

[小规模全局最优证明](PREFIX.md) · [16 token 下界](LOWER16.md) · [长序列构造、证明和下载](LONG.md)

在 squish 根目录执行。全部为 CPU 工作。Python 脚本使用 uv。全域验收使用留存的预测与电路，不需重新访问 LLM。重新编译依赖见 HANDOFF.md。标签验收使用 Python 标准库和 GCC 编译的本地证明检查器。另做符号检查时 uv 会解析 dd 依赖。开放递推与反例见[分解实验](FORMULAS.md)。最新 904 门方案见[降深与省门交替实验](DEPTH.md)。[层间分段](BARRIERS.md)、[读出](READOUT_PROOF.md)、[位级成本](WORD_COST.md)各有独立入口。新增精确综合与全局重写见 [第三轮复验](ROUND3.md)。
16 token 的完整下界复验会编译 C++ 穷举器并重放 DRAT 证明，需要 GCC、G++ 和 uv。单独验证下界可执行 `uv run --python 3.13 --with python-sat==1.8.dev24 lower16/check45.py 3120 302`。下方 certify.py 也会调用它，本次整树复验约半小时。


```sh
uv run --no-project certify.py 8 16
uv run --no-project verify_barriers.py
uv run --python 3.12 audit.py
```

此命令按固定起始符后的括号序列枚举。第 i 位 0 表示左括号，1 表示右括号，对应序列位置 i+1。每个预测位置输出两位，低位表示 P，高位表示 T，00 表示 F。起始符固定，输出原样保留，不占输入或逻辑。所有候选与上游逐行记录核对，每张电路的 SHA-256、门数、深度、首个反例和错误输入总数见 results/dyck*/certificate.json。注意 ideal.control 是错误对照，不能当作模型候选。它的误差见 delta.json。

## 从发布程序重建

[上游程序](https://github.com/princeton-nlp/TransformerPrograms/tree/59970de542e14406d8f3d01bbd30097276959865/programs/rasp_categorical_only/dyck1) 和权重请按 HANDOFF.md 放入 models/dyck。dyck.py 校验两份输入的 SHA-256。上游运行环境为 NumPy 2.2.6、pandas 2.2.3。每个进程缓存相同的只读 CSV 表，原 run 与原浮点分类器不改。CPU 并行度可用 --workers 设置。

```sh
uv run --python 3.13 models/dyck/oracle.py 8
uv run --python 3.13 models/dyck/oracle.py 16
PYTHONHASHSEED=0 uv run --no-project dyck.py
for n in 8 16; do
  for mode in raw fold token head layer; do PYTHONHASHSEED=0 uv run --no-project ablate.py "$n" "$mode"; done
done
uv run --python 3.13 dyck_opt.py
uv run --python 3.13 dyck_direct.py
uv run --python 3.13 sift.py
uv run --python 3.13 exceptions.py
uv run --python 3.13 propose_dyck.py
uv run --python 3.13 portfolio.py
uv run --no-project hidden.py
uv run --no-project certify.py 8 16
uv run --no-project view.py
node verify_view.cjs
```

ABC 取 Ubuntu amd64 的 yosys-abc 0.66-1，执行文件 synthesis/bin/abc 的 SHA-256 为 370c05f3437b26a165e760a5106f2e3882b1666fa9ed3113169b3c5aa5e00276。若缺失，下载该版本发行包并用 dpkg-deb -x 提取 usr/bin/yosys-abc 至此，核对摘要。算法参数见 compare.py 中 LOCAL、SAT。ABC 导入时先自行结构哈希，门数一律读导出的 AAG。切勿将 ABC 入口日志的已折叠规模当成原始可达门数。

dyck.py 将冻结程序中的 24 个因果分类注意力头和 12 个分类 MLP 编译成 one-hot 组合逻辑。自位置匹配的代价是匹配数，较早位置的代价是距离，同分优先靠前位置。没有匹配回退位置 0。CSV 十进制读出权重统一乘 10¹¹ 后精确编码，各对类别逐一求分差，位宽按各输入项最大绝对值之和取足，平分优先 F、P、T。此数学读出与 pandas 浮点加法不预设逐位等价。接受依据仅限冻结接口全部预测标签的穷举比对。推理时无可寻址存储、权重加载或复用调度。

dyck_opt.py 从算术电路自身求出完整真值表，多输出共享 ROBDD 后再降到 AIG。sift.py 在 7 位穷举全部排列，15 位按单变量插入筛选，候选前八进入 ABC。exceptions.py 将理想括号识别电路与模型错误的精确残差异或。propose_dyck.py 在原实验中使用本机留存的 default 回复，只解析受限参数，同时跑固定逆序的 18 个无模型对照。内部相等只说明与编译器一致，最终以 certificate.json 为准。

## 真实位置编码表与校准

```sh
for m in natural reverse decoder0 decoder1 decoder6 decoder7 decoder8 decoder9 decoder10 decoder12 decoder16; do
  uv run --no-project embedding.py "$m"
done
uv run --no-project embed_abc.py
uv run --no-project bench.py
uv run --no-project orders.py results/linear
uv run --no-project propose.py
uv run --no-project bench.py --layers 1
uv run --no-project bench.py --layers 2
uv run --no-project bench.py --layers 2 --n 16
for n in 8 16 32; do uv run --python 3.13 symbolic.py "$n" 2; done
uv run --python 3.13 compare.py linear tiny8x1 tiny8x2 tiny16x2 tiny32x2
uv run --python 3.13 collapse.py
uv run --python 3.13 invent.py
uv run --no-project bounds.py
uv run --no-project visualize.py
```

位置编码的 decoder0 为共享 9 位译码但各输出独立 OR 的基线，decoder1 增加少数极性与全局结构共享，更大编号表示分组行数。原始 uint8 表、提取与已知混合精度限制见 models/README.md。位置在真实固定上下文中通常是常量，单表实验测量的是完整索引接口，不能累乘成整网节省量。

合成校准的 raw 均剔除无扇出门，constructed 字段另列构造总数。16 位以内全域位并行验证。32 位以独立描述的符号规范构造全部输出差异的析取，用 Z3 4.15.4 检查 UNSAT。SAT 反例记录在 sat.json、rejected、results/invention。峰值为进程或子进程运行期间最高 RSS，不能视作单阶段增量。硬件指标仅计二输入 AND，反相边、常量、扇出和布线免费。

## 离线查看

运行 `uv run --no-project view.py` 从逐电路证书生成 index.html 和获胜电路的逐门 SVG。页面完全本地运行，嵌入原始模型标签表供比对，电路输出由独立的 JavaScript AIG 求值器产生。标签表没有进入待测电路。运行 `node verify_view.cjs` 可在无浏览器环境检查两个上下文的每个输入，验证内嵌数据、门逻辑、错误计数与切换操作。浏览器排版未实测。

## 二轮下界与无标签重建

```sh
uv run --no-project hidden.py
uv run --no-project verify_lower.py
uv run --no-project test_hidden.py
uv run --no-project restriction_alt.py
PYTHONHASHSEED=0 uv run --python 3.12 no_table.py
```

[证明说明](LOWER.md)给出消去规则，验证器独立按行检查证明树。最后一条命令在空临时工作目录里仅放入 dyck1.py 和 dyck1_weights.csv 两份上游数据，不复制 oracle 表、原始电路或已优化电路。复用本仓代码和 ABC 工具。模型先编译成结构化电路，再逐门组合 CUDD 3.0.0 布尔函数做跨位置共享，所有分支都用规范根相等检查。局部公式库只处理三输入以内的小窗口。结束后才对照已有候选的摘要，然后自动移除临时目录。需要保存完整中间产物时，在原目录依次运行以下脚本。

```sh
PYTHONHASHSEED=0 uv run --python 3.12 sparse_readout.py
uv run --python 3.12 symbolic_share.py
uv run --python 3.12 mixed.py
uv run --python 3.12 compose_check.py
uv run --python 3.13 chart.py
```

第一条会额外用原始标签检验两份算术电路。图表生成依赖系统的 Noto Sans CJK 字体，只输出静态 PNG。
