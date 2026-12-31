# 保留一部分旧逻辑，能多省几门？

从[逐引脚改接](EDGES.md)的两张图出发，完整重跑旧替换器就能各省两门。允许替换式引用原本准备删除的内部节点，又各省一门。两个起点有共同的优化历史，这组数据不能预测其他模型的平均收益。

| 起点 | 只用锥外信号 | 允许锥内信号 | 最终深度 |
|---|---:|---:|---:|
| [927 门](results/partial/edges/report.json) | [925](results/partial/edges/outside.json) | [924](results/dyck16/partial.aag) | 45 |
| [928 门](results/partial/edges_short/report.json) | [926](results/partial/edges_short/outside.json) | [925](results/dyck16/partial_mid.aag) | 42 |

若需要保留深度 37，可用 [927 门版](results/dyck16/partial_short.aag)。三个版本都通过[全域枚举](results/dyck16/certificate.json)与[全部 30 位输出的 BDD 等价验证](results/audit.json)。

## 节点 829 为什么可以改写

在 927 门起点上，删除节点 829 会让包括它在内的 16 个门失去用途。旧搜索排除全部 16 个门。新搜索保留其中的节点 827 及其前驱，共 13 门。用节点编号记信号，替换式为

```
829 ← 376 ∧ ¬(827 ∧ 563)
```

这个式子只需在最终标签对节点 829 敏感的 2,059 个输入上匹配。原先的 16 门变为 13 个保留门和两个新门。若多个引脚共用前驱，取前驱集合的并集计费。即使两个候选在待匹配行上相同，留下的门也可能不同，因此搜索去重时同时比较所需行和保留门集合。

第一轮旧方法只命中 668，新方法还命中 669 和 829。668 嵌在 669 的逻辑中，不能把三个命中相加。按根编号倒序尝试，接受 829、669 后再改 668 没有额外收益。第二轮再省一门。对照组也跑到没有命中，未用单轮结果和多轮结果比较。

## 相同信号为何不能直接照搬

浅图只接受第一轮对 837 的替换，就能从 928 门降至 927 门，深度保持 37。另一个分支同时改写了 487，深度增到 42。把这个分支第二轮的替换搬回浅图时，按完整真值匹配根和三个输入信号，仍有 **21 个输入**的预测发生变化，第一个反例是 5954。[拒绝记录](results/partial/edges_short/transfer.json)和[错误电路](results/partial/edges_short/transfer.rejected)单独保留。

原因是根的值和替换式都相同，哪些差异能传到输出却取决于下游。重新扫描浅图只命中了根 595 和 594，见[扫描结果](results/partial/edges_short/depth_scan.json)。这个反例说明复用改写时还要重新检查可观察性。

## 边界与复验

只搜索单根、最多两个新 AND、按保留集合计费后严格省门的表达式。每根找到一种可行表达式就停止，批量应用后按整图结果决定是否接受。没有命中不排除等成本过渡、多根联合搜索或更大替换式。独立检查器从输出向前重建每个命中的真值及实际保留节点数，覆盖两个起点和对照中的 14 次命中记录，含重复的对照命中。

从仓库根目录执行以下命令。搜索依赖 Python 3.13 和 NumPy 2.2.6。只核查留存证据可从第二个代码块开始。

```sh
for base in edges edges_short; do
  uv run --python 3.13 --with numpy==2.2.6 python resub/partial.py "$base"
  uv run --python 3.13 --with numpy==2.2.6 python resub/outside.py "$base"
done
uv run --python 3.13 --with numpy==2.2.6 python resub/depth37.py
```

```sh
uv run --no-project python resub/check_partial.py
cmp results/partial/edges/2.aag results/dyck16/partial.aag
cmp results/partial/edges_short/2.aag results/dyck16/partial_mid.aag
cmp results/partial/edges_short/depth37.aag results/dyck16/partial_short.aag
uv run --no-project python certify.py 16
uv run audit.py
```
