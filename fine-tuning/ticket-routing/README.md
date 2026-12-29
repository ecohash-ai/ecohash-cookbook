# Route support tickets without code

[Read the tutorial · From Dataset to API](no-code-ticket-classifier.md) · [中文教程](no-code-ticket-classifier.zh-CN.md)

Train a classifier that returns one label per ticket. All tickets are synthetic. No Python is required for the Console workflow.

1. In [Fine-tuning Datasets](https://console.ecohash.com/datasets/new), upload only [tickets.jsonl](tickets.jsonl) in chat format. Expect 144 rows, 48 per queue. Keep [validation.csv](validation.csv) separate.
2. Choose **Train with this dataset**. Use a base model available for both training and serving in the same region. Review the estimate before approval. Training and hosting may incur charges.
3. Find the registered adapter in [Fine-Tuned Adapters](https://console.ecohash.com/fine-tuned-models). In [Model Instances](https://console.ecohash.com/model-instances), deploy its matching base with multi-LoRA enabled. Wait for the instance to run, attach the adapter once and confirm its status.
4. In a compatible chat client, select the base and then the adapter by its full alias. Use a fresh chat per ticket and the system instruction below. Record both predictions before revealing the expected queue in the spreadsheet.

> Route this ticket. Reply with exactly one label: billing, access, or technical.

## Optional API comparison

Save [predict.py](predict.py), [score.py](score.py) and [validation.csv](validation.csv) together. Run these commands in that folder with Python 3.9+ and no extra packages. Enter your instance number, [API key](https://console.ecohash.com/api-keys) and the two IDs shown by the client, base first. The 36 inference requests may incur charges.

```sh
python3 predict.py
python3 score.py predictions.csv
```

Scoring uses exact label matches. For a manually completed validation sheet, run `python3 score.py`. Move predictions.csv before rerunning. These 18 tickets illustrate the workflow. Release dedicated test instances and revoke temporary keys when done.

EcoHash Team
