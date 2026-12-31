# Squish

[原委托研究地图](RESEARCH.md)按研究问题整理方法、反例和结论。

Squish 把冻结的离散 Transformer 展开成组合电路，测量在完整输入域保留全部输出标签时，电路能缩小多少。主实验是一个公开训练的三层 Dyck-1 分类 Transformer。固定起始符，穷举后续括号输入，保留模型原有的每个位置预测，包括它预测错的标签。验收按二输入 AND 计门，反相、常量和扇出免费。不证明浮点分数等价，也不外推到稠密大模型整网。

![16 token 门数对照](results/dyck16/comparison.png)

页面中的首个例子可以切换括号，比较模型、电路和理想括号规则。输入 `888` 的末位预测为 F，输入 `120` 的末位预测为 P。电路保留模型行为，即使它与理想规则不同。16 token 的 32,768 种输入均通过逐位验证，最小实测为 [924 门、深度 45](results/dyck16/partial.aag)，[927 门方案](results/dyck16/partial_short.aag)的深度只有 37，[三种深度的对照](PARTIAL.md)均已验证，已证下界为 44 门。8 token 的[全局最优值为 18 门](PREFIX.md)。

## 从 8 到 16,384 个位置

[全局最优性证明](PREFIX.md)给出了原模型 3 到 8 token 的精确最小值。[长上下文实验](LONG.md)固定循环位置编码，保留全前缀注意力。16K 是独立的扩展模型。它有 16,383 个自由输入，全部 32,766 位输出已展开为一个组合电路。

![逐级放大与优化对照](results/long/scale.svg)

[新版 16K 电路](results/long/group.aig.xz)用 [分组读出](LONG_GROUP.md) 从上图的 156,913,958 门降至 138,793,921 门。

原版可下载二进制 AIGER，解压后可直接读取。[32 token](results/long/32.aig.xz) · [64 token](results/long/64.aig.xz) · [16K](results/long/16384.aig.xz)。运行 `uv run --no-project long_release.py` 可检查三个压缩包、证明记录和远距离反例。

## 哪些实验改变了判断？

- [层间边界](BARRIERS.md)　逐段综合要 109,605 门。即使把跨段信号全部作为额外输出，联合综合也只要 43,080 门。
- [跨位置的双输出改写](WINDOWS.md)　一个位置只换 AND 的结合顺序，另一个位置就能省门。default 在有解的四个诊断窗口里改小了两个，程序对照也能做到。
- [字级与位级成本](WORD_COST.md)　相同的真实投影矩阵上，加法次数更少的实现反而可能需要更多 AND 门。

## 离线查看

在 GitHub 仓库页面选择 **Code → Download ZIP**，解压后打开其中的 `index.html`。页面不需要服务器或网络请求。证书摘要、输入标签和演示电路数据已嵌入页面。也可以单独下载 [index.html](index.html)，但要查看相关说明和电路文件，建议下载整个仓库。

## 复验

在仓库根目录运行全域证书检查，再生成离线页并核对页面逻辑。

```sh
uv run --no-project certify.py 8 16
uv run --no-project view.py
node verify_view.cjs
```

[完整复验步骤](REPRODUCE.md) · [研究结果与边界](RESULTS.md) · [交接](HANDOFF.md) · [读出通道结构](INTERNAL.md) · [跨长度布尔递推实验](FORMULAS.md)
