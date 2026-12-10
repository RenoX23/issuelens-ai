"""Run a bounded, CPU-only LoRA validation experiment."""

import argparse
import json
import random
import time
from pathlib import Path

import numpy as np
import psutil
import torch
from huggingface_hub import hf_hub_download
from peft import LoraConfig, TaskType, get_peft_model
from torch.utils.data import DataLoader, Dataset
from transformers import BertConfig, BertForSequenceClassification, BertTokenizer

from scripts.audit_dataset import digest
from scripts.classification_baselines import LABELS, issue_text, report
from scripts.classification_data import prepare

MODEL = "prajjwal1/bert-tiny"
REVISION = "6f75de8b60a9f8a2fdf7b69cbd86d9e64bcb3837"
VOCAB_SHA = "07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3"


class Issues(Dataset):
    """Tokenized issue text and integer labels."""

    def __init__(self, rows: list[dict[str, str]], tokenizer: BertTokenizer) -> None:
        self.encoded = tokenizer(
            [issue_text(row) for row in rows],
            truncation=True,
            max_length=128,
            padding="max_length",
            return_tensors="pt",
        )
        self.labels = [LABELS.index(row["label"]) for row in rows]

    def __len__(self) -> int:
        return len(self.labels)

    def __getitem__(self, index: int) -> dict[str, torch.Tensor]:
        return {
            **{key: value[index] for key, value in self.encoded.items()},
            "labels": torch.tensor(self.labels[index]),
        }


def main() -> None:
    """Evaluate fixed LoRA on validation or the previously exposed test."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    random.seed(42)
    np.random.seed(42)
    torch.manual_seed(42)
    torch.set_num_threads(4)
    vocab = Path("data/raw/bert-tiny/vocab.txt")
    if digest(vocab) != VOCAB_SHA:
        raise ValueError("BERT vocabulary hash mismatch")
    for filename, expected in {
        "config.json": "cf3179684f7c360dd6185962d480e7d426ceb8fe49f5db7b64bdc15dba0b8798",
        "pytorch_model.bin": "dab2c2bddcfb48ea430ef63fd76d46d67d704487844d967256a50dd7d7fd0a66",
    }.items():
        cached_path = Path(
            hf_hub_download(MODEL, filename, revision=REVISION, local_files_only=True)
        )
        if digest(cached_path) != expected:
            raise ValueError(f"Model file hash mismatch: {filename}")
    train, validation, test, metadata = prepare(Path("data/raw"))
    if args.test:
        train, validation = train + validation, test
    tokenizer = BertTokenizer(vocab=str(vocab), do_lower_case=True)
    config = BertConfig.from_pretrained(MODEL, revision=REVISION, local_files_only=True)
    config.num_labels = 3
    model = BertForSequenceClassification.from_pretrained(
        MODEL, revision=REVISION, config=config, local_files_only=True
    )
    model = get_peft_model(
        model,
        LoraConfig(
            task_type=TaskType.SEQ_CLS,
            r=4,
            lora_alpha=8,
            target_modules=["query", "value"],
        ),
    )
    optimizer = torch.optim.AdamW(
        (p for p in model.parameters() if p.requires_grad), lr=0.0003
    )
    train_data, validation_data = (
        Issues(train, tokenizer),
        Issues(validation, tokenizer),
    )
    loader = DataLoader(
        train_data,
        batch_size=8,
        shuffle=True,
        generator=torch.Generator().manual_seed(42),
    )
    process = psutil.Process()
    peak = process.memory_info().rss
    start = time.perf_counter()
    model.train()
    for _epoch in range(2):
        for batch in loader:
            optimizer.zero_grad()
            loss = model(**batch).loss
            if not torch.isfinite(loss):
                raise RuntimeError("Non-finite loss")
            loss.backward()
            optimizer.step()
            peak = max(peak, process.memory_info().rss)
    train_seconds = time.perf_counter() - start
    predictions = []
    model.eval()
    start = time.perf_counter()
    with torch.inference_mode():
        for batch in DataLoader(validation_data, batch_size=8):
            batch.pop("labels")
            predictions.extend(model(**batch).logits.argmax(dim=-1).tolist())
            peak = max(peak, process.memory_info().rss)
    inference_seconds = time.perf_counter() - start
    trainable, total = model.get_nb_trainable_parameters()
    print(
        json.dumps(
            {
                "model": MODEL,
                "revision": REVISION,
                "vocab_sha256": VOCAB_SHA,
                "configuration": {
                    "seed": 42,
                    "threads": 4,
                    "epochs": 2,
                    "batch_size": 8,
                    "max_length": 128,
                    "learning_rate": 0.0003,
                    "lora_rank": 4,
                    "lora_alpha": 8,
                },
                "split": {
                    **metadata,
                    "train": len(train),
                    "evaluation": len(validation),
                    "evaluation_set": "previously_exposed_test"
                    if args.test
                    else "validation",
                },
                "trainable_parameters": trainable,
                "total_parameters": total,
                "train_seconds": train_seconds,
                "evaluation_inference_seconds": inference_seconds,
                "peak_sampled_rss_bytes": peak,
                "evaluation": report(
                    validation, [LABELS[index] for index in predictions]
                ),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
