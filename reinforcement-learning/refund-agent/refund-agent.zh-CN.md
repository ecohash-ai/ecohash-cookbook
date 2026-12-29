[English](refund-agent.md)

# 从 RL 训练到在线 API：部署你的退款助手

![EcoHash · Deploy your refund agent on one RTX PRO 6000](images/cover.png)

示例商店规定金卡会员退货免收手续费，退款助手却在一半符合条件的金卡会员退款申请中扣除了这笔费用。在[《从 82% 到 99%：用强化学习训练 Agent 背后的模型》](https://ecohash.com/blog/rl-training-for-your-agent)中，我们保留了原有的工具和提示词，用强化学习改进了模型。对 500 笔模拟退款请求，金额精确到分的正确率从 82.4% 提升到了 98.6%。

训练结束后，应用怎么用上这个模型？本文沿用 [rl-agent-starter](https://github.com/ecohash-ai/rl-agent-starter)，带你把训练导出的 LoRA 适配器保存到共享文件系统，在模型仓库中绑定基础模型，再用一张 RTX PRO 6000 部署服务，最后通过公网 API 验证退款助手的工具调用。

![训练并导出、注册模型、启动实例、调用 API](images/steps-en.svg)

## 1. 训练和部署共用一个共享文件系统

在 [Storage → Shared Filesystems](https://console.ecohash.com/shared-filesystems) 创建或选择一个**共享文件系统（Shared Filesystem）**。本例使用 ATL、50 GB，挂载路径为 `/mnt/shared`。

训练任务和模型实例挂载同一个共享文件系统，就能访问同一份文件，共用一份容量配额。本次检查点约占 **30 GiB**，另导出约 **323 MB** 的适配器。提交前请为两者留足空间。模型实例以只读方式访问这些文件，部署时无需再复制权重。

**云盘（Cloud Drive）** 同一时间只能挂载到一个实例，Model Instances 目前不能直接挂载云盘。[了解两种存储的区别](https://docs.ecohash.com/gpu-compute/storage)

> **已经完成上一篇？** 如果适配器已在共享文件系统中，直接跳到第 3 步。如果还在云盘中，按文末的迁移提示复制一次，再从第 3 步继续。两种情况都不用重新训练。

## 2. 让训练任务直接输出 LoRA

打开 [RL Training](https://console.ecohash.com/rl-training)，点击 **Submit Job**。

| 配置项 | 填写内容 |
|---|---|
| Job Name | refund-desk-rl |
| Region | ATL，与共享文件系统一致 |
| Nodes / GPUs per Node | 1 个节点，2 张 RTX PRO 6000 |
| Container Image | EcoHash Images → RL Training (Ray, veRL, CUDA 13) |
| Storage | 选择第 1 步的共享文件系统，挂载到 `/mnt/shared` |
| Maximum Run Time | 2 小时，提交前核对预留金额 |

![选择单节点双卡和 RL Training 镜像](images/job.jpg)

在 **Environment Variables** 中填入以下三行。首次运行请使用空的输出目录。

```text
MODEL=Qwen/Qwen2.5-7B-Instruct
CHECKPOINTS=/mnt/shared/refund-desk
ADAPTER_RANK=32
```

![启动命令、环境变量和共享文件系统](images/config.jpg)

在 **Start Command** 中粘贴以下命令并提交。

```bash
git clone https://github.com/ecohash-ai/rl-agent-starter && \
  cd rl-agent-starter && \
  git checkout --detach 61cadf5de5759ecfb642a93176592e6cae13f4d9 && \
  bash scripts/train.sh && \
  bash scripts/benchmark.sh
```

`train.sh` 在第 30 步结束时才保存检查点，`benchmark.sh` 导出适配器并评估效果。等 **Node 0 → Logs** 出现 `Benchmark finished`，记下日志里的 Adapter 路径。下一步只用这个目录。

```text
/mnt/shared/refund-desk/adapter/
├── adapter_config.json
└── adapter_model.safetensors
```

**实测**　30 步训练用时 39 分 54 秒。含容器启动、导出和评估，任务从创建到结束共 50 分 19 秒。预留 $7.56，实付 **$3.17**，退回 $4.39。

![训练成功与费用结算](images/result.jpg)

同一批 500 笔未参与训练的模拟订单，基础模型答对 413 笔（82.6%），加载 LoRA 后答对 498 笔（99.6%）。*结果仅反映本次示例的表现。*

![评估日志中的 base 和 refund-desk](images/logs.jpg)

## 3. 在模型仓库绑定基础模型和 LoRA

**LoRA 只保存训练得到的增量权重。** 部署时，vLLM 会先加载训练用的基础模型（base model，简称底模）`Qwen/Qwen2.5-7B-Instruct`，再加载第 2 步导出的适配器。

打开 [Registry → Models](https://console.ecohash.com/models)，点击 **Register Model**。

| 字段 | 填写内容 |
|---|---|
| Model Name | `refund-desk-v1` |
| Category / Framework | LLM / vLLM |
| Source / Filesystem | Shared filesystem，选择训练使用的同一个共享文件系统 |
| Path inside filesystem | `refund-desk/adapter` |
| Visibility | Private |

在 **Default startup command** 中保存以下命令。这样，下次选中仓库里的模型，部署页面就会自动填好启动参数。

```bash
vllm serve Qwen/Qwen2.5-7B-Instruct \
  --served-model-name base \
  --host 0.0.0.0 \
  --port 8000 \
  --max-model-len 8192 \
  --enable-lora \
  --max-lora-rank 32 \
  --lora-modules refund-desk=/mnt/shared/refund-desk/adapter \
  --enable-auto-tool-choice \
  --tool-call-parser hermes
```

> **复制命令时，请保留续行时使用的反斜杠，反斜杠后不要加空格或注释。**
>
> - **路径**　表单填相对路径 `refund-desk/adapter`，`--lora-modules` 等号右侧填容器内的绝对路径，精确到 `adapter` 目录。
> - **模型名**　`--served-model-name base` 给底模命名。`--enable-lora` 开启适配器支持，`--lora-modules` 等号左侧的 **`refund-desk`** 是调用适配器的名字。
> - **秩**　`--max-lora-rank 32` 必须覆盖 `adapter_config.json` 里的 `r` 值。
> - **工具调用**　最后两行让 vLLM 解析 Qwen 的工具请求。订单查询仍由你的应用执行。

本例在启动时从 Hugging Face 下载底模，使用实例临时缓存，不占用共享文件系统配额。如果也要长期保存底模，请为权重额外留出空间。按 BF16 粗估，7B 约需 14 GB，14B 约需 28 GB，以实际文件大小为准。下载好完整底模后，把命令首行的仓库名换成它的挂载路径即可。

![注册时填相对路径，选择 Private 并保存默认启动命令](images/model.jpg)

点击 **Register Model**，状态显示 **Registered** 后继续。

## 4. 用单卡启动模型实例

打开 [Model Instances](https://console.ecohash.com/model-instances)，点击 **Deploy Endpoint**。

1. 选择 **vLLM → Your models / HuggingFace → Pick one of your models**，从列表选 **refund-desk-v1 — filesystem**。
2. 确认地域锁定为 ATL，启动命令已带上 `--lora-modules refund-desk=...`。直接输入 Hugging Face 仓库名不会自动挂载共享文件系统。
3. 选择 **1 张 RTX PRO 6000、1 个副本**，核对费用后点击 **Deploy**。

![从已注册模型带入挂载路径和启动命令](images/deploy.jpg)

等实例进入 **Running**，记下详情页的实例 ID。从容器组创建到就绪用了 **2 分 50 秒**。本次单卡费率为 **$1.89/小时**，页面预留的 $45.36 对应 24 小时。实际费用取决于运行时长。

## 5. 从 Playground 到公网 API

### 在 Playground 检查服务

打开实例详情页的 **Playground**，发送 `Reply with OK.`。看到回复，说明实例已经可以接收请求。

![Playground 显示 Model: base，回复 OK](images/chat.jpg)

**先看模型名。** 如果页面显示 `base`，这次对话只验证了底模。接下来用实例代理明确指定 `refund-desk`。

### 用一条 curl 调用 LoRA

打开 **API Examples**。确认示例使用的模型名。


> **调用 LoRA 时，地址和模型名要一起换。** 用下方的实例代理地址，将 `123` 替换为自己的实例 ID。请求体的 `model` 填 **`refund-desk`**，与启动命令中的别名一致。

从 [API Keys](https://console.ecohash.com/api-keys) 获取密钥并在本地设置 `ECOHASH_API_KEY` 环境变量。发送一笔模拟订单，查看助手先调用哪个工具。

```bash
curl -sS https://api.ecohash.com/inference-instances/123/proxy/v1/chat/completions \
  -H "Authorization: Bearer $ECOHASH_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "refund-desk",
    "temperature": 0,
    "messages": [
      {"role":"system","content":"Look up the order before calculating a refund."},
      {"role":"user","content":"What refund is due for order ORD-92126?"}
    ],
    "tools": [{"type":"function","function":{
      "name":"get_order",
      "parameters":{"type":"object","properties":{
        "order_id":{"type":"string"}
      },"required":["order_id"]}
    }}]
  }'
```

本次响应的 **`model` 为 `refund-desk`**，`choices[0].message.tool_calls` 中出现 `get_order`，参数为 `ORD-92126`。此时 `content` 为空是正常的，模型在等应用返回订单信息。

完整的 [退款 Agent](https://github.com/ecohash-ai/rl-agent-starter/blob/61cadf5de5759ecfb642a93176592e6cae13f4d9/scripts/evaluate.py) 会执行工具，查询订单、会员和退款政策，再把结果发回模型。本次通过公网调用，四轮响应均来自 `refund-desk`，最终返回 **`REFUND: 39.10`**（2 × $23 × 85%）。示例只计算金额，不会发起真实退款。其他调用方式请参阅 [EcoHash API 文档](https://docs.ecohash.com/user-inference/calling-endpoint)。

**测试结束后**，如果暂时不用服务，在 **Model Instances** 点击 **Stop**，避免继续计费。共享文件系统单独计费，保留适配器后，下次可直接从第 4 步开始。

---

## 补充（可选）｜把上一篇的适配器从云盘迁到共享文件系统

> **仅适用于适配器保存在云盘中的情况。** 已按本文第 2 步导出的读者可以跳过。请先将下方 `src` 改为云盘中的实际适配器路径。

只需迁移一次。等原任务释放云盘后，在相同地域新建一个临时 [GPU Instance](https://console.ecohash.com/gpu-instances)。在 **Storage** 同时挂载云盘到 `/workspace/drive`，挂载共享文件系统到 `/mnt/shared`。

打开临时实例的 **Terminal**，执行以下命令。它只复制适配器的两个文件，并检查副本是否一致。若目标目录已存在，命令会停止，避免覆盖已有版本。

```bash
(
set -eu
mountpoint -q /workspace/drive
mountpoint -q /mnt/shared
src=/workspace/drive/refund-desk/adapter
dst=/mnt/shared/refund-desk/adapter
test -s "$src/adapter_config.json"
test -s "$src/adapter_model.safetensors"
mkdir -p /mnt/shared/refund-desk
mkdir "$dst"
for file in adapter_config.json adapter_model.safetensors; do
  cp "$src/$file" "$dst/"
  cmp "$src/$file" "$dst/$file"
done
ls -lh "$dst"
)
```

确认两个文件都通过校验后，停止临时 GPU 实例，回到第 3 步注册模型。
