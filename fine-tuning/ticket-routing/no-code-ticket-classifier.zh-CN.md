[English](no-code-ticket-classifier.md)

# 从数据集到 API：无代码微调并部署客服工单分类器

![无代码微调并发布在线服务](images/cover.png)

客服系统收到一条工单，该交给哪个团队？在 EcoHash 上传 144 条已标注的对话，完成无代码微调并发布在线服务后，客服系统就能通过 API 获取一个队列标签。

> “The invoice still counts seats we removed before renewal.”
>
> 续费前移除的席位仍然出现在账单上。
>
> 基座模型 `technical` → 微调后 **billing**

在 18 条未参与训练的工单上，正确分流的数量从 **6 条（33.3%）提升到 15 条（83.3%）**。样本量较小，启用自动分流前，请用自己的业务工单再做验证。

![从标注工单到在线分流 API](images/routing-flow.svg)

[训练集 · 144 条对话](tickets.jsonl) · [验证集 · 18 条工单](validation.csv)

开始前，确认账户能在同一地域训练和部署同一个基座模型。两个文件都使用模拟数据。仅上传 **tickets.jsonl**，将 **validation.csv** 保存在本地，供部署后独立验证。

## 1. 上传训练数据

打开 [Fine-tuning Datasets → New Dataset](https://console.ecohash.com/datasets/new)，将数据集命名为 **ticket-routing**。选择 **Upload (chat format)**，选中 JSONL 文件，点击 **Create & Upload**。

确认 144 条样本都已就绪，点击 **Train with this dataset**。每段对话都以一个标签结束。账单问题用 `billing`，登录问题用 `access`，软件故障用 `technical`。

## 2. 在控制台完成微调

选择 **Platform models → llama-3.1-8b-instruct**，并选择同样支持部署该模型的地域。将任务命名为 **ticket-router-v1**。如果要向他人提供微调后的模型，请以“Llama”开头为模型命名。

本例训练 3 轮，学习率为 0.0002，LoRA rank 为 16，alpha 为 32，micro batch size 为 1。其余设置保留默认值。

点击 **Submit**，核对预估费用后选择 **Approve & Train**。

训练完成后，EcoHash 会将训练得到的权重增量自动注册为 LoRA 适配器。打开 [Fine-Tuned Adapters](https://console.ecohash.com/fine-tuned-models)，记下适配器名称、基座模型和地域。

## 3. 发布在线服务

已有兼容的运行中实例时，可直接跳到挂载步骤。新建实例时按以下步骤操作。

1. 打开 [Model Instances → Deploy Endpoint](https://console.ecohash.com/model-instances)，选择 **vLLM** 和 **llm** 类别。启用 **multi-LoRA**，将适配器数量上限设为 2。
2. 在 **EcoHash Models** 中选择与训练时相同的基座模型和地域。保留自动生成的启动命令，使用一个副本。核对配置后点击 **Deploy**。

![启用 multi-LoRA 并将适配器数量上限设为 2](images/enable-lora.jpg)

实例进入 **running** 状态后，打开 **Overview → Attach Adapter**，选中已注册的适配器，点击一次 **Attach**。

**等适配器状态变为 attached。** 槽位被占用时，适配器可能仍在加载。复制 **API Endpoint** 和包含后缀的完整适配器别名。客服系统调用时要指定该别名，才能使用微调后的模型。

## 4. 验证在线服务

在实例的 Playground 中，确认可以选择完整的适配器别名并设置系统指令。如果缺少其中一项，请使用同时支持这两项功能的聊天客户端。使用外部客户端时，在 [API Keys](https://console.ecohash.com/api-keys) 创建仅用于模型调用的密钥，将 **Compute access** 设为 **Off**。按 **API Examples** 配置地址与认证信息，妥善保管密钥。

如果客户端无法识别适配器别名，先暂停对比。仅收到基座模型的回复，无法确认适配器是否生效。

打开 **validation.csv**，暂时隐藏 **Expected queue** 列。如果客户端支持生成参数，将两个模型的 temperature 都设为 0，最大输出长度设为 16 个 token。两次测试均使用以下英文系统指令。

> Route this ticket. Reply with exactly one label: billing, access, or technical.

将第一条英文工单原文作为用户消息发送。上面的账单示例预期返回 **billing**。每条工单都新建对话，将结果填入 **Fine-tuned prediction** 列。切换到基座模型，重复测试相同的 18 条工单，填写 **Base prediction** 列。最后显示标准答案，分别统计两列完全匹配的条数，除以 18 得到准确率。

## 实测效果

| 队列 | 基座模型 | 微调后 |
| --- | ---: | ---: |
| 账单 | 0/6 | 5/6 |
| 登录 | 0/6 | 4/6 |
| 技术 | 6/6 | 6/6 |
| 准确率 | 33.3% | 83.3% |

两次 API 测试的 temperature 均为 0，最大输出长度均为 16 个 token。微调后多分对了 9 条工单，仍有 2 条登录工单和 1 条账单工单分错。这里的准确率根据独立验证集上的标签完全匹配计算，与训练面板的指标分开统计。

客服系统使用该服务期间，请保持实例运行。试用结束后，撤销临时密钥，解除适配器挂载，停止专用测试实例。请保留仍在使用的共享实例。

[可选的 Python 验证](README.md#optional-api-comparison)

**EcoHash Team** · EcoHash 提供支持
