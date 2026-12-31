# Squish

[原委托研究地图](RESEARCH.md)列出已回答的问题、尚缺的证据和跨位置、跨矩阵对照。

Squish 把冻结的离散 Transformer 展开成组合电路，测量在完整输入域保留全部输出标签时，电路能缩小多少。主实验是一个公开训练的三层 Dyck-1 分类 Transformer。固定起始符，穷举后续括号输入，保留模型原有的每个位置预测，包括它预测错的标签。验收按二输入 AND 计门，反相、常量和扇出免费。不证明浮点分数等价，也不外推到稠密大模型整网。

![16 token 门数对照](results/dyck16/comparison.png)

页面中的首个例子可以切换括号，比较模型、电路和理想括号规则。输入 `888` 的末位预测为 F，输入 `120` 的末位预测为 P。电路保留模型行为，即使它与理想规则不同。16 token 的 32,768 种输入均通过逐位验证，当前电路为 937 门，已证下界为 39 门。8 token 的已证范围为 16–18 门。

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
