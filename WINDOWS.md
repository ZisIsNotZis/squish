# 两个位置一起改写，为什么能再省门？

[937 门图](UNORDERED.md)已尝试过从现有信号中找导线、一门和两门替换。它仍有一个盲点。一个位置里换一下 AND 的结合顺序，成本不变，却可能刚好算出另一个位置需要的值。

**这一阶段最少门数的实测结果是 [933 门、深度 45](results/dyck16/regroup.aag)。如果愿意多用一门，[934 门、深度 37](results/dyck16/shallow.aag) 保留了上一版的深度。** 两份电路以及中间的 936、935 门图，都通过了 [32,768 条预测](results/dyck16/certificate.json)和[全部 30 位的符号等价复验](results/audit.json)。

## 从一个窗口看机制

在 937 门图中，节点 505 通向第 14、15 个括号的输出，节点 798 只通向第 15 个。把编号 8、74、106、122、503 的信号记为 a、b、c、d、e。令 u = b ∧ ¬e。原方案与新方案分别为

```
原    505 = (¬d ∧ ¬c) ∧ ¬u       798 = ¬c ∧ a
新    t   = ¬c ∧ ¬u              505 = ¬d ∧ t       798 = t
```

第一路在所有叶赋值上等价。第二路只需在最终预测对 798 敏感的 43 个输入上相同。两路合计从 4 门降到 3 门。第一个窗口的收益改变了后续的可选信号和独占逻辑，必须在新图上重新计算。

## 怎样检查两个根

[窗口生成器](windows.py)取两个没有前后依赖、下游位置集合不同、各自独占逻辑的边界至少共享一条信号的根。一起移除两根及失去全部用途的前驱，保留 4–5 个边界输入、4–7 个可删门的窗口。本组实际只有 4、5 个可删门。对两根强制 00、01、10、11，计算哪些最终标签会改变。把相同叶赋值对应的全部输入的允许输出对取交集。一个输入都到不了的叶赋值允许全部四种组合。

用 Z3 为每个窗口寻找少一门的有向无环实现，允许反相、直接取输入、共享和无用门。检查所有允许行，找到解后重建全图并穷举全部标签。负结果是本编码的求解器返回值，没有归档独立不可满足证明，不用于提高全局下界。

| 起点 | 等量叶与门的窗口 | 五叶四门窗口 | 可缩小的窗口 |
|---|---:|---:|---:|
| [1,410](results/windows/reverse_sat/control.json) | 233 | 未测 | 169 |
| [937](results/windows/unordered/extra.json) | 97 | 920 | 1 |
| [936](results/windows/paired/extra.json) | 95 | 912 | 13 |
| [935](results/windows/refined/extra.json) | 95 | 915 | 0 |

1,410 门用作历史对照，未对它做逐轮优化。937 门的唯一命中就在额外的 920 个窗口中。936 门的 13 个命中都涉及 855、856 两个内部节点，不能累加。按根编号顺序接受第一组，再次搜索没有命中。

把第一个例子推广为[结合顺序实验](regroup.py)。将仅有一个使用者、没有反相边的相邻 AND 展平，任选两个因子先相与。若其结果或反相在另一个根可观察的输入上等于原值，且不依赖那个根，就尝试复用。每轮对所有命中重建整图，先选门少的，再选较浅的。直接从 [937 门](results/regroup/unordered/report.json) 出发停在 934 门、深度 45。从 [935 门](results/regroup/refined/report.json) 出发先到 934 门、深度 37，再到 933 门、深度 45。两种搜索互补。没有穷举所有变量分解和多根组合。

## default 能否在真实窗口中找到改写？

从已求解的窗口中选了四个有解的历史样本、两个无解的 937 门样本，四叶、五叶都有。给模型原始局部接线和允许输出表，不给求解器答案。限制为比原窗口少一门。首次没有合格电路时可重试一次，错误表达式给出首个反例。温度 0，每次上限 4,096 token。[评测程序](window_model.py)只解释有界的有符号连线，不执行模型代码。

[可解样本](results/windows/reverse_sat/proposals.json)中，编号 0 首次找到可用解，编号 13 收到反例后找到另一种接线。两者分别把原图降到 1,409 门，均通过全域比对。编号 12、17 两次都错。[另外两题](results/windows/unordered/proposals.json)各有一次回答无解，另一次给了错误接线。回答无解本身不构成证明。这些是按可解性选取的诊断样本，不能估计任意窗口的成功率。模型确实做出了有效改写，但没有取得程序对照找不到的门数收益。933 门方案来自程序搜索。

## 复验

直接重放模型提案和留存电路，无需访问服务。模型原始交互保留在本机，公开表达式、错误行、用量和时延。

```sh
uv run --no-project window_model.py
SQUISH_BASE=reverse_sat uv run --no-project window_model.py
uv run --python 3.12 audit.py
uv run --no-project certify.py 8 16
```

重建搜索时固定 Z3。各轮以留存的同名 AAG 为起点。换求解器版本可能得到不同接线。

```sh
for base in reverse_sat unordered paired refined; do
  SQUISH_BASE=$base uv run --python 3.13 --with z3-solver==4.15.4.0 windows.py
  if [ "$base" != reverse_sat ]; then
    SQUISH_BASE=$base uv run --python 3.13 --with z3-solver==4.15.4.0 window_extra.py
  fi
done
uv run --no-project regroup.py
cmp results/regroup/refined/0.aag results/dyck16/shallow.aag
cmp results/regroup/refined/1.aag results/dyck16/regroup.aag
```
