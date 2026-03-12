"""
Fine-tune microsoft/codebert-base on CVEFixes C/C++ for vulnerability detection.

Strategy
--------
- Exclude the 200 held-out test samples from training
- Draw a balanced subset of the remaining data (default: 1000 vuln + 1000 safe)
  to keep CPU training time ≤ 90 minutes
- Fine-tune CodeBERT with a binary classification head for 3 epochs
- Evaluate on the same 200-sample test set used in all other experiments

Prerequisites:
    pip install torch==2.0.1 transformers scikit-learn
    (index-url https://download.pytorch.org/whl/cpu for CPU-only)

Usage:
    # Quick test (100 training samples, 1 epoch)
    python experiments/devign_vs_llm/run_finetune_codebert.py --max_train 100 --epochs 1

    # Full training (~1 hour on CPU)
    python experiments/devign_vs_llm/run_finetune_codebert.py

    # Use GPU if available
    python experiments/devign_vs_llm/run_finetune_codebert.py --max_train 5000
"""
import os
import sys
import time
import math
import random
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

sys.path.append(str(Path(__file__).parent.parent.parent))
from utils.mylogger import MyLogger

MODEL_ID = "microsoft/codebert-base"
# 128 tokens captures the first ~60 lines of code (most CVEs are in top portion).
# Reduces attention computation by (128/512)^2 ≈ 16x vs max_length=512,
# making CPU fine-tuning feasible (~1 hour for 500 training samples).
MAX_LEN = 128
DEFAULT_BATCH = 16
DEFAULT_EPOCHS = 3
DEFAULT_MAX_TRAIN = 1000   # 500 vuln + 500 safe; ~60 min on CPU with max_len=128
LR = 2e-5
SEED = 42


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    import torch
    torch.manual_seed(seed)


def load_split_data(full_csv, test_csv, max_train_per_class, logger):
    """
    Load full CVEFixes dataset, exclude test samples, return balanced train/val splits.
    """
    logger.log("Loading full CVEFixes dataset...")
    df_full = pd.read_csv(full_csv)
    df_test = pd.read_csv(test_csv)

    test_ids = set(df_test["Unnamed: 0"].tolist())
    df_train_pool = df_full[~df_full["Unnamed: 0"].isin(test_ids)].copy()
    # Drop rows with missing code or missing vul label
    df_train_pool = df_train_pool.dropna(subset=["code", "vul"]).copy()
    df_train_pool["vul"] = df_train_pool["vul"].astype(bool)
    logger.log(f"Training pool (after removing test samples and NaN rows): {len(df_train_pool)}")

    # Balance classes
    vuln  = df_train_pool[df_train_pool["vul"]].sample(
        n=min(max_train_per_class, (df_train_pool["vul"]).sum()),
        random_state=SEED
    )
    safe  = df_train_pool[~df_train_pool["vul"]].sample(
        n=min(max_train_per_class, (~df_train_pool["vul"]).sum()),
        random_state=SEED
    )
    df_balanced = pd.concat([vuln, safe]).sample(frac=1, random_state=SEED)

    # 85 / 15 train / val split
    n_val = max(1, int(len(df_balanced) * 0.15))
    df_val   = df_balanced.iloc[:n_val]
    df_train = df_balanced.iloc[n_val:]

    logger.log(f"Train: {len(df_train)}  (vuln={df_train['vul'].sum()}, "
               f"safe={(~df_train['vul']).sum()})")
    logger.log(f"Val:   {len(df_val)}  (vuln={df_val['vul'].sum()}, "
               f"safe={(~df_val['vul']).sum()})")

    return df_train, df_val


class CodeDataset:
    def __init__(self, df, tokenizer, max_len=MAX_LEN):
        self.codes  = df["code"].astype(str).tolist()
        self.labels = df["vul"].astype(int).tolist()
        self.tokenizer = tokenizer
        self.max_len = max_len

    def __len__(self):
        return len(self.codes)

    def __getitem__(self, idx):
        import torch
        enc = self.tokenizer(
            self.codes[idx],
            max_length=self.max_len,
            padding="max_length",
            truncation=True,
            return_tensors="pt",
        )
        return {
            "input_ids":      enc["input_ids"].squeeze(0),
            "attention_mask": enc["attention_mask"].squeeze(0),
            "labels":         torch.tensor(self.labels[idx], dtype=torch.long),
        }


def collate_fn(batch):
    import torch
    return {
        "input_ids":      torch.stack([b["input_ids"]      for b in batch]),
        "attention_mask": torch.stack([b["attention_mask"] for b in batch]),
        "labels":         torch.stack([b["labels"]         for b in batch]),
    }


def evaluate(model, dataset, batch_size, device, logger):
    import torch
    model.eval()
    all_preds, all_labels = [], []
    n = len(dataset)

    with torch.no_grad():
        for start in range(0, n, batch_size):
            batch_items = [dataset[i] for i in range(start, min(start + batch_size, n))]
            batch = collate_fn(batch_items)
            input_ids = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)
            labels = batch["labels"].to(device)

            out = model(input_ids=input_ids, attention_mask=attention_mask)
            preds = out.logits.argmax(dim=-1)
            all_preds.extend(preds.cpu().tolist())
            all_labels.extend(labels.cpu().tolist())

    from sklearn.metrics import (
        accuracy_score, precision_score, recall_score, f1_score
    )
    acc  = accuracy_score(all_labels, all_preds)
    prec = precision_score(all_labels, all_preds, zero_division=0)
    rec  = recall_score(all_labels, all_preds, zero_division=0)
    f1   = f1_score(all_labels, all_preds, zero_division=0)
    logger.log(f"  Acc={acc:.3f}  Prec={prec:.3f}  Rec={rec:.3f}  F1={f1:.3f}")
    return f1, all_preds, all_labels


def run_finetune_experiment(
    full_csv="datasets/CVEFixes_v1.0.7/cvefixed_c_cpp_method.csv",
    test_csv="experiments/devign_vs_llm/data/sample_data.csv",
    output_dir="experiments/devign_vs_llm/results/codebert_finetuned",
    max_train=DEFAULT_MAX_TRAIN,
    epochs=DEFAULT_EPOCHS,
    batch_size=DEFAULT_BATCH,
):
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification

    os.makedirs(output_dir, exist_ok=True)
    log_file = os.path.join(output_dir, "experiment.log")
    logger = MyLogger(log_file)

    set_seed(SEED)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    logger.log("=" * 70)
    logger.log("CODEBERT FINE-TUNING EXPERIMENT")
    logger.log("=" * 70)
    logger.log(f"Start time:   {datetime.now()}")
    logger.log(f"Model:        {MODEL_ID}")
    logger.log(f"Device:       {device}")
    logger.log(f"Max train/class: {max_train // 2}")
    logger.log(f"Epochs:       {epochs}")
    logger.log(f"Batch size:   {batch_size}")

    # ------------------------------------------------------------------ data
    max_per_class = max_train // 2
    df_train, df_val = load_split_data(full_csv, test_csv, max_per_class, logger)
    df_test = pd.read_csv(test_csv)

    # ------------------------------------------------------------------ model
    logger.log(f"\nLoading tokenizer and model: {MODEL_ID}")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    model = AutoModelForSequenceClassification.from_pretrained(
        MODEL_ID, num_labels=2
    ).to(device)

    # ------------------------------------------------------------------ datasets
    train_ds = CodeDataset(df_train, tokenizer)
    val_ds   = CodeDataset(df_val,   tokenizer)
    test_ds  = CodeDataset(df_test,  tokenizer)

    # ------------------------------------------------------------------ training
    optimizer = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    n_train = len(train_ds)
    steps_per_epoch = math.ceil(n_train / batch_size)
    total_steps = steps_per_epoch * epochs

    logger.log(f"\nTraining: {n_train} samples, {steps_per_epoch} steps/epoch, "
               f"{total_steps} total steps")

    best_val_f1 = 0.0
    model_save_path = os.path.join(output_dir, "best_model")

    for epoch in range(1, epochs + 1):
        model.train()
        epoch_loss = 0.0
        t_epoch = time.time()

        # Shuffle indices
        indices = list(range(n_train))
        random.shuffle(indices)

        for step_i, start in enumerate(range(0, n_train, batch_size)):
            batch_items = [train_ds[indices[i]]
                           for i in range(start, min(start + batch_size, n_train))]
            batch = collate_fn(batch_items)

            input_ids      = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)
            labels         = batch["labels"].to(device)

            optimizer.zero_grad()
            out  = model(input_ids=input_ids,
                         attention_mask=attention_mask,
                         labels=labels)
            loss = out.loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()

            epoch_loss += loss.item()

            if (step_i + 1) % max(1, steps_per_epoch // 4) == 0 or step_i == steps_per_epoch - 1:
                elapsed = (time.time() - t_epoch) / 60
                logger.log(
                    f"  Epoch {epoch}/{epochs}  Step {step_i+1}/{steps_per_epoch}"
                    f"  Loss={epoch_loss/(step_i+1):.4f}  {elapsed:.1f}min"
                )

        epoch_mins = (time.time() - t_epoch) / 60
        logger.log(f"Epoch {epoch} done in {epoch_mins:.1f} min  "
                   f"avg_loss={epoch_loss/steps_per_epoch:.4f}")

        logger.log("Val metrics:")
        val_f1, _, _ = evaluate(model, val_ds, batch_size, device, logger)

        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            model.save_pretrained(model_save_path)
            tokenizer.save_pretrained(model_save_path)
            logger.log(f"  Saved best model (val F1={val_f1:.3f})")

    # ------------------------------------------------------------------ test eval
    logger.log("\n" + "=" * 70)
    logger.log("TEST SET EVALUATION (200-sample CVEFixes held-out set)")
    logger.log("=" * 70)

    # Reload best model
    best_model = AutoModelForSequenceClassification.from_pretrained(
        model_save_path
    ).to(device)
    best_tokenizer = AutoTokenizer.from_pretrained(model_save_path)
    test_ds_final = CodeDataset(df_test, best_tokenizer)

    test_f1, preds, labels = evaluate(
        best_model, test_ds_final, batch_size, device, logger
    )

    # Save predictions
    df_test = df_test.copy()
    df_test["prediction"] = preds
    df_test["ground_truth"] = labels
    df_test["inference_time"] = 0.0
    df_test["unparseable"] = False
    df_test["correct"] = (df_test["prediction"] == df_test["ground_truth"]).astype(int)
    df_test.rename(columns={"Unnamed: 0": "sample_id"}, inplace=True)

    pred_path = os.path.join(output_dir, "predictions.csv")
    df_test[["sample_id", "ground_truth", "prediction", "cwe_id",
             "inference_time", "unparseable", "correct"]].to_csv(pred_path, index=False)
    logger.log(f"\nSaved predictions to: {pred_path}")
    logger.log(f"Best val F1: {best_val_f1:.3f}  |  Test F1: {test_f1:.3f}")
    logger.log(f"End time: {datetime.now()}")
    logger.log("\n" + "=" * 70)
    logger.log("FINE-TUNING EXPERIMENT COMPLETE")
    logger.log("=" * 70)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--full_csv", type=str,
                        default="datasets/CVEFixes_v1.0.7/cvefixed_c_cpp_method.csv")
    parser.add_argument("--test_csv", type=str,
                        default="experiments/devign_vs_llm/data/sample_data.csv")
    parser.add_argument("--output", type=str,
                        default="experiments/devign_vs_llm/results/codebert_finetuned")
    parser.add_argument("--max_train", type=int, default=DEFAULT_MAX_TRAIN,
                        help="Total balanced training samples (default: 2000 = 1000+1000)")
    parser.add_argument("--epochs", type=int, default=DEFAULT_EPOCHS)
    parser.add_argument("--batch_size", type=int, default=DEFAULT_BATCH)
    args = parser.parse_args()

    run_finetune_experiment(
        full_csv=args.full_csv,
        test_csv=args.test_csv,
        output_dir=args.output,
        max_train=args.max_train,
        epochs=args.epochs,
        batch_size=args.batch_size,
    )
