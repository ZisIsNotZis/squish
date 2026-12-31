# 最少还要多少门

门库、预测标签和输入域见 [研究入口](AGENTS.md)。以下实验以 7d2a823 的 19、1,068 门为基线。复现从项目根目录运行，ABC 版本见 [复验](REPRODUCE.md)。

## 8 token 的全局界

[新电路](results/dyck8/prefix.aag)在 128 个序列上为 18 门、深度 11。先共享前三位全部未闭合的信号。第四位结束时分辨高度 4、2 和 0，复用从高度 0 重新打开的信号，同时计算第五位是否有效和高度是否为 1。第六位恰好闭合等于第五位高度 1 且输入右括号。最后一位复用第六位闭合状态。旧 19 门方案深度只有 8，两种成本有取舍。这种前缀递推在 16 token 会丢失真实预测错误。

[消去树](LOWER.md)先保证至少有 9 个非平凡输出类和 4 个额外节点。在任一最小 DAG 中，互补等价的信号只需保留一个，可消去常量、相同两脚或没有用户的中间门。因此给每个输出类指定一个门，其余 k 个按照拓扑序编号不会遗漏最小解。编码中的输出代表可任选反相，各门选择两个不同源的任意相位，源编号递增只去掉 AND 交换对称。传递全序确保无环，但没有规定输出必须在隐藏门之后。128 个赋值全部编码，每个门和每行都约束 AND 的双向含义。见 [编码器](exact8/synthesize.py)。

k=4、5、6 均不可满足。用独立 [DRAT-trim](https://github.com/marijnheule/drat-trim/tree/2e3b2dc0ecf938addbd779d42877b6ed69d9a985) 检查原证明后，重新核对压缩归档的 DIMACS 和精简证明摘要，解压再次验证通过。源代码、许可证和版本在 exact8/checker。三个搜索分别约 50,355、114,404、582,440 次冲突，最长一次约 57 秒，原证明复核另约 54 秒。早期未刷新 C 文件缓冲区的截断文件未通过，保留失败日志。已知 18、19 门正例固定连线后均可满足并读回核对。证明依赖编码的完备性，检查器只证明给定 CNF 不可满足。额外剪枝试验不用于这三份证明。

16 门的无附加剪枝搜索约 839 秒，达到 500 万冲突预算。17 门的附加剪枝搜索约 375 秒，达到 200 万冲突预算。两次均返回 UNKNOWN。最优值仍可能为 16、17 或 18 门，不能据此排除前两个值。

```sh
uv run --no-project exact8/verify_proofs.py
uv run --python 3.12 --with python-sat==1.8.dev24 exact8/construct.py
uv run --python 3.12 exact8/synthesize.py test
uv run --python 3.12 exact8/synthesize.py prefix
mkdir -p _private/drat
gcc -O2 exact8/checker/drat-trim.c -o _private/drat/check
uv run --python 3.12 exact8/synthesize.py proof 2000000 4 5 6
uv run --python 3.12 exact8/synthesize.py cadical195 5000000 7
uv run --python 3.12 exact8/synthesize.py cadical195-cuts 2000000 8
cp exact8/prefix.aag results/dyck8/
```

## 16 token 的三种竞争解释

1. 残差稀疏是否就能大幅共享？[两种覆盖](residual/README.md)分别得到 2,722 和 2,805 门。只有 9 位出现误差，按位方案仍要 1,024 个蕴含项。曾误将部分覆盖算成跨输出复用，造成 567 个错误，首个输入为 376。
2. 多输出局部最小是否足够？[三叶精确搜索](multi/README.md)枚举到四门。1,068 门基线 131 个窗口中有 29 个局部变小，替换后全部未减少全图门数。再对两个根同时强制 00、01、10、11，取同一叶赋值下所有输入可接受组合的交集。利用 9,412 个可达函数集合寻找联合实现。18 门和 959 门方案分别检查 7 和 134 对，均无全图收益。每个集合只保留一种实现，无法排除其他连线更利于外部复用。
3. 哪些内部值真正影响输出？逐门同时翻转所有扇出，检查全部输出差异的并集。只需在并集内保持原值即可。对当前拓扑序下更早且在可删除锥外的存活信号查找导线、一个 AND 或两个 AND 的替代。两门搜索每相位最多检查 24 种首项剩余掩码。每次接受后重算并核对全域，不能把不同轮的无关条件混用。单门重写将 1,068 降至 1,029，但对 19 门基线无收益。与 ABC 和确定种子的重排交替后，一条分支停在 968，从中间 973 门分叉，依次得到 965、962、960、959。最后四轮没有继续减少。这是有限邻域的实测结果。此分支使用全域位集，独立无预测表重建仅覆盖此前的 1,068 门方案。

```sh
uv run --no-project resub/run.py results/dyck8/round0_compress.aag resub/n8 1
uv run --no-project resub/run.py results/dyck16/round15_compress.aag resub/n16 1
uv run --python 3.12 resub/refine.py resub/n16/round2.aag resub/pool
uv run --python 3.13 --with numpy==2.2.6 resub/run.py resub/pool/5_resubst.aag resub/triple 2
uv run --python 3.13 --with numpy==2.2.6 --with z3-solver==4.15.4.0 python resub/refine.py resub/triple/round0.aag resub/combined
uv run --python 3.13 --with numpy==2.2.6 resub/run.py resub/combined/3_resubst.aag resub/final 2
uv run --python 3.13 --with numpy==2.2.6 --with z3-solver==4.15.4.0 python resub/refine.py resub/final/round0.aag resub/end
cp resub/end/1_resubst.aag results/dyck16/observable.aag
uv run --no-project multi/relation.py exact8/prefix.aag multi/all8 --all
uv run --no-project multi/relation.py results/dyck16/observable.aag multi/winner --all
uv run --python 3.12 audit.py
uv run --no-project certify.py 8 16
uv run --no-project view.py
node verify_view.cjs
uv run --python 3.13 chart.py
```

[独立复验](results/audit.json)重新对照 168 份留存试验电路和冻结预测，再以 CUDD 把两个最少门方案各自与完整结构化模型的 14、30 个输出逐一比对。按[更新后的消去证明](LOWER.md)，16 token 只能保证最优值在 39 至 959 之间，上界与下界相差约 24.6 倍。不能从局部停滞推断可省空间很小。
