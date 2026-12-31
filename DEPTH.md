# 关键路径缩短后，门数也能下降吗？

从[部分保留逻辑锥](PARTIAL.md)的三张图分别出发。下表每格给出二输入 AND 门数和最大逻辑深度。深度按输入到输出最长路径上的门数计算，未计布线、扇出或实际工艺延迟。

| 起点 | 只改结合顺序 | 只改引脚 | 两者交替 |
|---|---|---|---|
| 924 / 45 | [924 / 42](results/depth/partial-balance/report.json) | [922 / 40](results/depth/partial-pin/report.json) | [922 / 37](results/depth/partial-both/report.json) |
| 925 / 42 | [925 / 39](results/depth/partial_mid-balance/report.json) | [923 / 40](results/depth/partial_mid-pin/report.json) | [923 / 37](results/depth/partial_mid-both/report.json) |
| 927 / 37 | [927 / 35](results/depth/partial_short-balance/report.json) | [925 / 37](results/depth/partial_short-pin/report.json) | [925 / 35](results/depth/partial_short-both/report.json) |

三组结果的共同点是，调整结合顺序缩短了路径，改接引脚各省两门。三张图来自同一模型和同一条优化路线，因此不能当作三个独立模型的证据。

## 两种操作怎样相互影响

只把单一使用者、正相连接的 AND 展开成一组因子。对这些因子，反复取两个最早算完的信号相与。已经被其他地方使用的中间结果仍作为一个整体，防止平衡时复制共享逻辑。

改接引脚时沿用[逐引脚可观察性](EDGES.md)。候选必须在所有能影响输出的行上相同。对每个引脚，选择比旧信号更早算完的最浅候选。同一轮从深到浅尝试批量改接，整批验证失败就二分。整图依次比较门数、最大深度和所有门的深度之和，严格改善才保留。重建时同时合并全域相等或互反的信号，并删去死门。

以 924 门图为例，第一次平衡后深度从 45 降到 42。61 个引脚有更浅的候选，联合接受其中 51 个，电路变成 923 门、深度 37。第二轮再省一门，后续只降低了内部深度之和。若仅按门数下降决定是否继续，就会错过第一步平衡。

## 允许同深度替换会怎样？

用上表第一行和第三行的交替优化结果做起点。每张图取八个种子，每个种子分别运行严格降深和允许同深度两种策略，各六步。每步以 40% 概率选择各个有候选的引脚，随机选一根符合条件的线，允许门数持平，再尝试平衡。

[32 条轨迹](results/depth/walk/report.json)都没有降低起点的门数或最大深度。有些轨迹略微降低了内部深度之和。两个起点已经没有可用的严格降深引脚，对照说明这里的短程同深度改接没能打破停滞。不能据此排除其他起点、较长搜索或临时增加门数的路线。

## 省门搜索为何又有了进展

对 924、927 门两张原图，上一轮最多允许新建两个 AND 的单根搜索分别命中零个和两个根。只允许用更浅的引脚、重新组合 AND，在不改变输出的情况下会改变内部信号。再次运行完全相同的单根搜索，第一轮分别找到 19、21 个可以缩小的根。即使禁用锥内信号复用，仍有 17、19 个命中。这表明相同的搜索器能否继续省门取决于它接到哪张图。这里没有分离每一次改接和每一次平衡各自的因果贡献。

| 阶段 | 门数优先起点 | 较浅起点 |
|---|---:|---:|
| 进入降深前 | 924 / 45 | 927 / 37 |
| 首轮交替降深 | 922 / 37 | 925 / 35 |
| [左路](results/partial/balanced/report.json)和[右路](results/partial/balanced_short/report.json)连续单根替换 | 909 / 41 | 911 / 40 |
| 再降深 | 906 / 38 | 908 / 38 |
| [左路](results/depth/cycle/balanced/report.json)和[右路](results/depth/cycle/balanced_short/report.json)再次替换 | 904 / 38 | 907 / 38 |

最后两张图再降深与扫描，均未发现新的省门替换。停止只涉及这两条确定的路线，不能排除其他电路。

[本轮三个取舍](results/depth/frontier.json)为 [904 门、深度 38](results/dyck16/front_38.aag)、[922 门、深度 37](results/dyck16/front_37.aag) 和 [925 门、深度 35](results/dyck16/front_35.aag)。只在本轮留存图中按门数和深度筛选，不代表全局最优。三者都通过 [32,768 行枚举](results/dyck16/certificate.json)和[全部 30 位输出的 BDD 复验](results/audit.json)。

## 重建

从仓库根目录按顺序运行。两个扫描分支各使用十个进程。独立检查保留结果时可直接运行最后三条命令。

```sh
run_depth() { uv run --python 3.13 --with numpy==2.2.6 python "$@"; }
for base in partial partial_mid partial_short; do run_depth depth_search.py "$base"; done
run_depth depth_walk.py
cp results/depth/partial-both/5.aag results/dyck16/balanced.aag
cp results/depth/partial_short-both/4.aag results/dyck16/balanced_short.aag
for base in balanced balanced_short; do
  run_depth resub/partial.py "$base"
  run_depth depth_cycle.py "$base"
done
uv run --no-project python depth_frontier.py
uv run --no-project python resub/check_partial.py
uv run --no-project python certify.py 16
uv run audit.py
```
