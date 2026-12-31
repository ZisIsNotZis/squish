# Dyck-8 全域最优性记录

这份记录汇总 `exact8/` 的精确综合尝试和失败边界。精确 SAT 搜索没有证明 16 门或 17 门不存在，也没有找到 17 门电路。后来的[分支证明](PREFIX.md)已确认最小值为 18。这里保留直接编码未能判定的条件与代价。

## 研究对象与计价

冻结的 `models/dyck/oracle8.txt` 定义全部 (2^7=128) 个输入上的 14 个位置标签位。输出保留原始预测，包括错误预测。按函数与反函数合并，并排除常量和输入后，共有 9 个非平凡输出类。代价是二输入 AND；常量、反相和扇出免费。

`exact8/prefix.aag` 有 18 个 AND、深度 11。`exact8/prefix.json` 记录它对 128 个输入逐位无误。`k9_cadical195_0_cuts.json` 也把该电路映射进精确合成编码并返回 SAT。

## 精确 SAT 的结论

编码把 9 个非平凡输出类固定为输出门，其余 `k` 个门作为隐藏门。门输入可取任意较早信号及其反相；所有隐藏门都必须有扇出。无冲突限制的 UNSAT 结果只排除恰好 `k` 个隐藏门的电路，较小预算由下界证明另行排除。

| 目标总门数 | 隐藏门数 | 条件 | 结果 | 主要记录 |
|---:|---:|---|---|---|
| 13–15 | 4–6 | 原精确编码，保存 DRAT | UNSAT | `k4_cadical195_2000000_proof.json` 至 `k6_...` |
| 16 | 7 | 原编码，5,000,000 冲突预算 | UNKNOWN | `k7_cadical195_5000000.json` |
| 16 | 7 | 逐变量共因子割，2,000,000 预算 | UNKNOWN | `k7_cadical195_2000000_cuts.json` |
| 16 | 7 | 二、三变量共因子割，2,000,000 预算 | UNKNOWN | `k7_cadical195_2000000_subsets.json` |
| 17 | 8 | 原编码，2,000,000 预算 | UNKNOWN | `k8_cadical195_2000000.json` |
| 18 | 9 | 固定 `prefix.aag` 作为见证 | SAT | `k9_cadical195_0_cuts.json` |

三次新增运行的 CaDiCaL 冲突数分别达到 2,000,001、2,000,002 和 2,000,001，仍未定案。16 门二、三变量割公式有 8,440 个变量、230,038 个子句；17 门无割公式有 8,256 个变量、251,593 个子句。记录中的时间和峰值内存是单次 WSL 运行值，不代表不同机器上的性能保证。

## 二、三变量共因子割

对输入变量集合 (S)，把某个隐藏 AND 的任一输入直接接到 (S) 中变量的情形称为命中。固定 (S) 的任意赋值后，每个命中门都可化为常量或它的另一个输入，因此可以删掉。剩余共因子输出至少需要该共因子的隐藏门下界 (H)，所以命中门数量至多为 `k - H`。

实现枚举全部 21 个二变量集合和 35 个三变量集合；每个集合从其赋值共因子中选取一个已有下界最高的证明树。割只计隐藏门，并把同一门的多条直接输入合并成一次命中。证书保存在 [exact8/subset_cuts.json](exact8/subset_cuts.json)。独立检查器从冻结标签重建共因子，再用 `verify_lower.validate` 逐步检查每棵树，未调用生成器的自适应搜索。56 棵树均通过。

复验：

```sh
uv run --no-project exact8/verify_subset_cert.py
uv run --no-project exact8/verify_proofs.py
uv run --no-project exact8/verify_artifacts.py
```

第一条检查新增共因子下界证书。第二条解压并用 DRAT-Trim 重放 13、14、15 门的 UNSAT 证明。18 门最优性及其提升论证见 [prefix_opt/bound.py](prefix_opt/bound.py) 和对应的 [prefix_opt/check.py](prefix_opt/check.py)。

## 负结果：ABC 优化

对 18 门 `prefix.aag` 运行项目的 ABC `strash; rewrite; refactor; balance; resub; dch; ifraig` 流程后得到 [prefix_abc.aag](exact8/prefix_abc.aag)。ABC 的 CEC 通过；独立全域检查得到 20 AND、深度 8、128 个输入全匹配。该电路没有改善门数，保留它是为了记录这条路线的结果。

```sh
uv run --no-project synthesis/abc_optimize.py exact8/prefix.aag exact8/prefix_abc.aag
uv run --no-project exact8/verify_artifacts.py
```

## 结论范围

本页的直接 SAT 编码没有判定 16 门是否可达，也没有产出 17 门见证。新增共因子割的证书通过独立检查，但在已跑的预算内没有把 16 门搜索从 UNKNOWN 推到 SAT 或 UNSAT。全域最优性是否闭合，以 [prefix_opt](prefix_opt/bound.py) 的下界证明和后续结果为准。
