[简体中文](refund-agent.zh-CN.md)

# Deploy your refund agent on one RTX PRO 6000: from LoRA to a live API

![Deploy your refund agent on one RTX PRO 6000: from LoRA to a live API](images/cover.png)

At our sample store, Gold members never pay a restocking fee. Our refund agent used to deduct one on half of their eligible returns.

In [From 82% to 99%: train the model behind your agent with RL Training, step by step](https://ecohash.com/blog/rl-training-for-your-agent), we kept the same prompts and tools and trained the model behind the agent. On 500 refund requests, its accuracy went from 82.4% to 98.6%. We counted an answer as correct only if the amount was right to the cent.

That training run left us with a 323 MB LoRA adapter. How do you use it in an app?

We’ll deploy the base model and adapter together on one RTX PRO 6000. Your app can then call either one by name. We’ll use the same [example project](https://github.com/ecohash-ai/rl-agent-starter) to check the refund on order `ORD-92126`.

**Already have the adapter?** If it’s on a shared file system, go straight to Step 3. If you used a Cloud Drive in the first guide, follow the one-time copy instructions at the end of this page, then start at Step 3.

![Train and export the adapter, register the model, deploy an endpoint, and call the API](images/steps-en.svg)

## 1. Use the same shared file system for training and deployment

Go to [Storage → Shared Filesystems](https://console.ecohash.com/shared-filesystems) and select or create a shared file system. We used a 50 GB file system in Atlanta (ATL) mounted at `/mnt/shared`.

The training job and model instance share the same files and storage quota. Our checkpoint took up **about 30 GiB**, and the exported adapter added **323 MB**. Check that you have room for both. The model instance mounts the file system read-only, so it can load the adapter directly.

A **Cloud Drive** can attach to only one instance at a time. Model Instances currently can’t mount a Cloud Drive directly. [Compare storage options](https://docs.ecohash.com/gpu-compute/storage).

**Starting from scratch?** You’ll need two GPUs for training and one for deployment. You can release the training GPUs before you deploy. The job downloads the model and generates its own training examples.

## 2. Train the model and export the adapter

Open [RL Training](https://console.ecohash.com/rl-training) and click **Submit Job**.

| Setting | Value |
|---|---|
| Job Name | `refund-desk-rl` |
| Region | ATL, the same region as the shared file system |
| Nodes / GPUs per Node | 1 node with 2 RTX PRO 6000 GPUs |
| Container Image | EcoHash Images → RL Training (Ray, veRL, CUDA 13). We used `rl-training:v0.1.0`. |
| Storage | Select the file system from Step 1 and mount it at `/mnt/shared`. |
| Maximum Run Time | 2 hours |

Paste the following into **Start Command**. The job clones the repository for you. The checkout command selects the exact revision we tested.

```bash
git clone https://github.com/ecohash-ai/rl-agent-starter && \
  cd rl-agent-starter && \
  git checkout --detach 61cadf5de5759ecfb642a93176592e6cae13f4d9 && \
  bash scripts/train.sh && \
  bash scripts/benchmark.sh
```

![The training form with two GPUs, the RL Training image, and the start command](images/job.jpg)

Scroll down to **Environment Variables**. Enter one setting per line. Use a new output directory for each run. If you change `CHECKPOINTS`, update both adapter paths in Step 3 to match.

```text
MODEL=Qwen/Qwen2.5-7B-Instruct
CHECKPOINTS=/mnt/shared/refund-desk
ADAPTER_RANK=32
```

Leave **Scratch path** at `/workspace`. Set **Maximum Run Time** to 2 hours and **Retries** to 0. Under **Storage**, verify that your shared file system is mounted at `/mnt/shared`. Ours is named `internal-fs`.

![Environment variables, run time, retries, and the storage mount](images/config.jpg)

Review the hold amount and click **Submit Job**.

The training script saves a checkpoint at the end of step 30. Then `benchmark.sh` exports the adapter and evaluates both models. Open **Node 0 → Logs** and look for `Benchmark finished`. Copy the adapter path from that line. **You’ll need only the adapter directory for deployment.**

```text
/mnt/shared/refund-desk/adapter/
├── adapter_config.json
└── adapter_model.safetensors
```

**Time and cost.** The 30 training steps took 39 minutes and 54 seconds. Including container startup, export, and evaluation, the job took 50 minutes and 19 seconds. EcoHash placed a $7.56 hold on our balance, charged **$3.17**, and released the remaining $4.39.

![Completed training job showing the final charge and the amount returned](images/result.jpg)

**How the models compared.** We reran the benchmark for this guide. The base model got 413 of 500 refunds right (82.6%). With the adapter, it got 498 right (99.6%). Both runs used the same 500 requests, all excluded from training. *These results are specific to this run and the sample store.*

![Benchmark results for base and refund-desk on the same 500 requests](images/logs.jpg)

## 3. Register the adapter with its base model

**A LoRA adapter stores only the weight updates learned during training.** At startup, vLLM loads the base model you trained with, `Qwen/Qwen2.5-7B-Instruct`, and then loads the adapter from Step 2.

Open [Registry → Models](https://console.ecohash.com/models) and click **Register Model**.

| Field | Value |
|---|---|
| Model Name | `refund-desk-v1` |
| Category / Framework | LLM / vLLM |
| Source / Filesystem | Choose **Shared filesystem** and select the file system you used for training. |
| Path inside filesystem | `refund-desk/adapter` |
| Visibility | Private |

The form already shows the `/mnt/shared/` prefix. Enter only `refund-desk/adapter`. The number `186` in the screenshot identifies our file system. Select yours from the list.

Paste this command into **Default startup command**. EcoHash will fill it in for you when you deploy this model.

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

> **Copy the entire command.** The form shows only the first few lines at a time. Keep each backslash at the end of its line, with no spaces or comments after it.
>
> - **Paths.** The form takes a relative path, `refund-desk/adapter`. In `--lora-modules`, use the absolute path inside the container after the equals sign. It must point to the `adapter` directory.
> - **Model names.** `--served-model-name base` names the base model. `--enable-lora` turns on LoRA support. Your app selects the adapter by the alias **`refund-desk`**, defined before the equals sign in `--lora-modules`.
> - **Rank.** Set `--max-lora-rank` to at least the value of `r` in `adapter_config.json`. We used 32.
> - **Tool calls.** The last two flags let vLLM recognize Qwen’s tool calls. Your app still runs the tools.

In this example, vLLM downloads the base model from Hugging Face at startup and caches it on the instance. The download doesn’t count against your shared storage quota.

To keep the base model on the shared file system, budget extra space for the weights. As a rough guide, BF16 weights take about 14 GB for a 7B model or 28 GB for a 14B model. Check the actual file sizes. Once you’ve downloaded the full model, replace the Hugging Face repository ID on the first line with the path to the mounted model directory.

![Private model registration with a relative adapter path and a default startup command](images/model.jpg)

Click **Register Model**. Once the status reads **Registered**, you’re ready to deploy.

## 4. Deploy the endpoint on one GPU

Open [Model Instances](https://console.ecohash.com/model-instances) and click **Deploy Endpoint**.

1. Choose **vLLM → Your models / HuggingFace → Pick one of your models**. Select **refund-desk-v1 — filesystem**.
2. Check that **Model Path** points to `/mnt/shared/refund-desk/adapter`. Scroll within **Startup Command** to verify that `--lora-modules` points to the same directory. The file system determines the region (ATL in this example). **Typing a Hugging Face repository ID directly won’t mount your shared file system.**
3. Select **one RTX PRO 6000 and one replica**, review the price, and click **Deploy**.

![The registered model supplies the mount path and startup command](images/deploy.jpg)

When the status changes to **Running**, note the instance ID on the details page. The inference pod was ready **2 minutes and 50 seconds** after it was created. At **$1.89 per hour**, the initial 24-hour hold was $45.36. Your final charge depends on how long you keep the instance running.

## 5. Test the endpoint in Playground and call the public API

### Check that the endpoint responds

On the instance details page, open **Playground** and send `Reply with OK.` We got back `OK`.

![Playground shows Model: base and the reply OK](images/chat.jpg)

**Check the model name.** If you see `base`, you’ve tested only the base model. To test the adapter, request `refund-desk` through the instance proxy.

### Test the adapter with curl

Open **API Examples**. Check which model the example selects.


> **Change both the URL and the model name.** Use the instance proxy URL below and replace `123` with your instance ID. Set `model` to **`refund-desk`**, the alias you assigned in the startup command.

Get a key from [API Keys](https://console.ecohash.com/api-keys) and set the `ECOHASH_API_KEY` environment variable in your local shell. Send this request to see how the model asks your app to look up a sample order.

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

In our response, **`model` was `refund-desk`**. The first entry in `choices[0].message.tool_calls` requested `get_order` with `order_id` set to `ORD-92126`. A `null` value for `content` is normal here. The model needs the order details before it can calculate the refund.

### How the agent gets to $39.10

The curl request stops at the first tool call. The [full refund agent](https://github.com/ecohash-ai/rl-agent-starter/blob/61cadf5de5759ecfb642a93176592e6cae13f4d9/scripts/evaluate.py) runs the tools to look up the order, the customer’s membership tier, and the refund policy. It sends the results back to the model.

In our end-to-end API test, all four responses came from `refund-desk`. This customer was a standard member. Two items at $23 each came to $46. The 15% restocking fee was $6.90, leaving **`REFUND: 39.10`**. The example calculates the amount without issuing a refund.

For other ways to call your endpoint, see the [EcoHash API documentation](https://docs.ecohash.com/user-inference/calling-endpoint).

**When you’re done testing**, click **Stop** in **Model Instances** if you no longer need the endpoint. Shared storage is billed separately. Keep the adapter on the file system and you can redeploy from Step 4.

---

## Optional: Move an existing adapter from a Cloud Drive

> **Skip this section if you exported the adapter in Step 2.** The source path below matches the first guide. Change `src` only if you saved your adapter elsewhere.

First, choose or create a shared file system in the same region as the Cloud Drive (see Step 1). After the original job releases the Cloud Drive, create a temporary [GPU Instance](https://console.ecohash.com/gpu-instances) in the same region. Under **Storage**, mount the Cloud Drive at `/workspace/drive` and the shared file system at `/mnt/shared`.

Open **Terminal** on the temporary instance and run the following commands. They copy the two adapter files and compare each copy with the original. If the destination directory already exists, the script stops to avoid overwriting it.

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

Once both files pass verification, stop the temporary GPU instance and return to Step 3 to register the model.
