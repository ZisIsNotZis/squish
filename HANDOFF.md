# Squish 交接

先读[原委托与结论边界](RESEARCH.md)。[双输出改写](WINDOWS.md)、[层间边界](BARRIERS.md)、[整数读出](READOUT_PROOF.md)与[字级和位级成本](WORD_COST.md)分别给出推导与复验。

从[研究目标和对照](AGENTS.md)了解为什么要把训练好的网络整体化简。[离线页](index.html)可直接打开，切换 8 或 16 token，比较模型、门电路和理想规则。试试输入 888 和 120。无需服务或浏览器自动化。

**当前结果**　原模型输出为全部位置的分类标签。16 token 的 32,768 个输入全域等价，从 915,165 个二输入 AND 降至 [933 个](WINDOWS.md)，已证下界 41。8 token 为 [18 门全局最优解](PREFIX.md)。[21 通道证明](INTERNAL.md)只对固定读出接口成立。稠密矩阵对照只覆盖整数点积。不要把这些结果当成大型模型整网结论。当前没有后台实验需要接续。

**从仓库根验证**　需要 uv、GCC 和 Node.js。先执行前两行，第三行会重新生成证书并重放 SAT 证明。

```sh
node verify_view.cjs
uv run --no-project witness.py
uv run --no-project certify.py 8 16
```

[完整复验](REPRODUCE.md)和[精确搜索断点](ROUND3.md)说明了工具版本与搜索预算。独立检查留存电路无需原权重。重新编译需从 [TransformerPrograms 固定版本](https://github.com/princeton-nlp/TransformerPrograms/tree/59970de542e14406d8f3d01bbd30097276959865/programs/rasp_categorical_only/dyck1) 按其授权取得 dyck1.py 与 dyck1_weights.csv，放入 models/dyck。dyck.py 会核对摘要。稠密参数与可还原参数的部分和图、位置译码电路不随公开版分发，按 [模型记录](models/README.md) 与 [结构对照](INTERNAL.md) 重建。ABC 外部二进制路径为 synthesis/bin/abc。DRAT 检查器的来源与许可证见 exact8/checker。

原始委托、旧历史和模型请求回复仅本机留存，不要整库镜像推送。公开版的提案脚本缺少缓存时需要通过环境变量 SQUISH_CHAT_URL 指定约定服务的完整聊天端点，并用 SQUISH_API_KEY 提供令牌（见 chat_api.py），运行会向该端点发送实验摘要，新答复不代表旧实验。只做复验时不要运行这些提案脚本。[递推表达式与反例](FORMULAS.md)可离线重放。

**若重新开展研究**　先看[状态分解](STATES.md)和[内部共享](INTERNAL.md)的失败边界。最有区分力的延伸是测试同时替换多个位置后能否摊薄特征生成成本，按整图门数和全域一致性验收。当前仅交接，不自动续跑。
