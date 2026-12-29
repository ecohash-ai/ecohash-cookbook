[简体中文](no-code-ticket-classifier.zh-CN.md)

# From Dataset to API: Fine-Tune and Deploy a Ticket Classifier Without Code

![Fine-tune without code and deploy a live API](images/cover.png)

**Launch a support ticket classifier on EcoHash without writing code.** Upload labeled conversations, train a model and put it online. Your help desk can then send a ticket and get one queue name back.

> “The invoice still counts seats we removed before renewal.”
>
> Base model `technical` → Fine-tuned **billing**

On 18 unseen tickets, routing accuracy rose from **33.3% (6/18)** to **83.3% (15/18)**. The sample is small, so check your own cases before automating routing.

![From training data to a routing API](images/routing-flow.svg)

[Training set · 144 chats](tickets.jsonl) · [Validation set · 18 tickets](validation.csv)

Before you start, check that your account can train and deploy the same base model in one region. Upload only **tickets.jsonl**. Keep **validation.csv** on your computer for a separate check after deployment. Both files contain synthetic examples.

## 1. Upload your training data

Open [Fine-tuning Datasets → New Dataset](https://console.ecohash.com/datasets/new). Name it **ticket-routing**, choose **Upload (chat format)** and select the JSONL file. Click **Create & Upload**.

When the dataset shows 144 examples ready for training, choose **Train with this dataset**. Each conversation ends with one label — `billing` for payments, `access` for sign-in issues or `technical` for software faults.

## 2. Train without code

Choose **Platform models → llama-3.1-8b-instruct** and a region where you can also deploy that model. Name the job **ticket-router-v1**. If you make the fine-tuned model available to others, begin its model name with “Llama”.

Use 3 epochs, a learning rate of 0.0002, LoRA rank 16, alpha 32 and a micro batch size of 1. Leave other settings at their defaults.

Click **Submit**. Review the estimate and select **Approve & Train**.

After training and registration finish, open [Fine-Tuned Adapters](https://console.ecohash.com/fine-tuned-models). EcoHash automatically registers the learned changes as a LoRA adapter. Note its name, base model and region.

## 3. Bring the classifier online

1. Open [Model Instances → Deploy Endpoint](https://console.ecohash.com/model-instances). Select **vLLM** and category **llm**. Enable **multi-LoRA** and set the maximum to two adapters.

2. Under **EcoHash Models**, pick the same base model and region used for training. Keep the generated startup command and one replica. Review the allocation and click **Deploy**.

![Enable multi-LoRA with two available slots](images/enable-lora.jpg)

Wait for **running**. In **Overview → Attach Adapter**, select your registered adapter and click **Attach** once. If you already have a compatible running instance, start here.

**Ready to serve?** Check that the adapter says **attached**. An occupied slot can still mean loading. Copy the **API Endpoint** and full adapter alias, including its suffix. Your integration must select the adapter to get the fine-tuned response.

## 4. Test the live service

In the instance Playground, check whether you can select the exact adapter alias and set a system instruction. If either option is missing, use a chat client that supports both. For an external client, create a model-only key in [API Keys](https://console.ecohash.com/api-keys) with **Compute access → Off**. Use the endpoint and authentication settings shown in **API Examples**. Keep the key private.

Make sure the selected model matches the adapter alias. If your client cannot resolve it, pause the comparison. A reply from the base model cannot verify the adapter.

Open **validation.csv** and hide the **Expected queue** column. If your client exposes generation settings, use temperature 0 and a 16-token limit for both models. Give both models the same system instruction.

> Route this ticket. Reply with exactly one label: billing, access, or technical.

Send the first ticket as the user message. The invoice example should return **billing**. Start a fresh chat for each ticket. Record each label under **Fine-tuned prediction**. Switch to the base model and repeat the same 18 tickets under **Base prediction**. Reveal the expected labels and divide each column’s exact matches by 18.

## How our classifier performed

| Queue | Base | Fine-tuned |
| --- | ---: | ---: |
| Billing | 0/6 | 5/6 |
| Access | 0/6 | 4/6 |
| Technical | 6/6 | 6/6 |
| Accuracy | 33.3% | 83.3% |

We used temperature 0 and a 16-token limit for both API runs. The adapter routed nine more tickets correctly. It still missed two access issues and one billing issue. These scores measure exact matches on the held-out tickets, separate from the training dashboard metrics.

Keep the instance running while the help desk uses it. After a trial, revoke the test key, detach the adapter and stop your dedicated test instance. Leave shared endpoints running.

[Optional Python comparison](README.md#optional-api-comparison)

**EcoHash Team** · Supported by EcoHash
