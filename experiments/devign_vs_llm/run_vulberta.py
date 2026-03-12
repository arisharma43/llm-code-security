"""
Run VulBERTa inference on the 200 CVEFixes samples.

VulBERTa is a RoBERTa-based model pre-trained and fine-tuned specifically
for vulnerability detection (Hanif & Maffeis, 2022).

Model used: mrm8488/vulberta-fine-tuned-mvd_d2a
  - Fine-tuned on the D2A vulnerability dataset
  - Binary classification: 0 = safe, 1 = vulnerable

Prerequisites:
    pip install torch transformers --index-url https://download.pytorch.org/whl/cpu

Usage:
    python experiments/devign_vs_llm/run_vulberta.py
    python experiments/devign_vs_llm/run_vulberta.py --max_samples 20
"""
import os
import sys
import time
import pandas as pd
from pathlib import Path
from datetime import datetime

sys.path.append(str(Path(__file__).parent.parent.parent))

from utils.mylogger import MyLogger

# Candidate model IDs (tried in order; first that loads is used).
# claudios/VulBERTa-MLP-MVD: trained on the MVD multi-dataset collection
#   (includes Devign, D2A, Draper, ReVeal, VulDeePecker) — best generalisation.
# mahdin70/codebert-devign-code-vulnerability-detector: CodeBERT on Devign.
MODEL_CANDIDATES = [
    "claudios/VulBERTa-MLP-MVD",
    "claudios/VulBERTa-MLP-Devign",
    "claudios/VulBERTa-MLP-D2A",
    "mahdin70/codebert-devign-code-vulnerability-detector",
]

MAX_INPUT_TOKENS = 512  # RoBERTa / CodeBERT limit


def load_model(logger):
    """Try each candidate model until one loads successfully."""
    try:
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        import torch
    except ImportError as e:
        logger.log(f"ERROR: {e}")
        logger.log("Install dependencies: pip install torch transformers "
                   "--index-url https://download.pytorch.org/whl/cpu")
        return None, None, None

    device = "cuda" if torch.cuda.is_available() else "cpu"
    logger.log(f"Device: {device}")

    for model_id in MODEL_CANDIDATES:
        try:
            logger.log(f"Trying model: {model_id}")
            tokenizer = AutoTokenizer.from_pretrained(
                model_id, trust_remote_code=True
            )
            model = AutoModelForSequenceClassification.from_pretrained(
                model_id, trust_remote_code=True
            )
            config = model.config
            model = model.to(device)
            model.eval()
            n = config.num_labels
            id2label = getattr(config, "id2label", {})
            logger.log(f"Loaded: {model_id}  ({n} labels: {dict(list(id2label.items())[:3])} ...)")
            return tokenizer, model, device, config
        except Exception as e:
            logger.log(f"  Failed ({type(e).__name__}): {e}")

    logger.log("ERROR: All candidate models failed to load.")
    return None, None, None, None


def predict_vulnerability(code, tokenizer, model, device, model_config):
    """
    Run inference for a single code snippet.

    Supports two model types automatically:
    - Binary (num_labels=2): label 0=safe, label 1=vulnerable
    - Multi-class CWE (num_labels>2): label 0=non-vulnerable, labels 1+ = CWE types

    Returns:
        (prediction: int, score: float)
        prediction: 1 = vulnerable, 0 = safe
        score: probability of being vulnerable
    """
    import torch

    inputs = tokenizer(
        code,
        return_tensors="pt",
        truncation=True,
        max_length=MAX_INPUT_TOKENS,
        padding="max_length",
    )
    inputs = {k: v.to(device) for k, v in inputs.items()}

    with torch.no_grad():
        outputs = model(**inputs)

    logits = outputs.logits
    probs = torch.softmax(logits, dim=-1).squeeze(0)   # shape: (num_labels,)

    num_labels = probs.shape[0]

    if num_labels == 2:
        # Binary: check whether label map assigns index 1 to vulnerable
        id2label = getattr(model_config, "id2label", {1: "vulnerable"})
        label1 = str(id2label.get(1, "vulnerable")).lower()
        if "non" in label1 or "safe" in label1 or "benign" in label1:
            # Label 1 is safe; invert
            vuln_prob = probs[0].item()
        else:
            vuln_prob = probs[1].item()
    else:
        # Multi-class CWE: label 0 = non-vulnerable, sum of labels 1+ = vuln prob
        vuln_prob = 1.0 - probs[0].item()

    prediction = int(vuln_prob >= 0.5)
    return prediction, vuln_prob


def run_vulberta_experiment(
    data_path="experiments/devign_vs_llm/data/sample_data.csv",
    output_dir="experiments/devign_vs_llm/results/vulberta",
    max_samples=None,
):
    os.makedirs(output_dir, exist_ok=True)
    log_file = os.path.join(output_dir, "experiment.log")
    logger = MyLogger(log_file)

    logger.log("=" * 70)
    logger.log("VULBERTA EXPERIMENT")
    logger.log("=" * 70)
    logger.log(f"Start time: {datetime.now()}")
    logger.log(f"Data:       {data_path}")
    logger.log(f"Output:     {output_dir}")

    # Load model
    logger.log("\nLoading model...")
    tokenizer, model, device, model_config = load_model(logger)
    if model is None:
        logger.log("Aborting: no model could be loaded.")
        return

    # Load data
    logger.log("\nLoading sample data...")
    df = pd.read_csv(data_path)
    if max_samples:
        n_each = max_samples // 2
        df = pd.concat([
            df[df["vul"]].head(n_each),
            df[~df["vul"]].head(n_each),
        ]).sample(frac=1, random_state=42).reset_index(drop=True)
        logger.log(f"Limited to {len(df)} balanced samples")

    logger.log(f"Total samples: {len(df)}")

    results = []
    start_time = time.time()

    for i, (_, row) in enumerate(df.iterrows()):
        sample_id = row["Unnamed: 0"]
        code = str(row["code"])
        ground_truth = int(row["vul"])
        cwe_id = row.get("cwe_id", "unknown")

        logger.log(f"\nSample {i+1}/{len(df)} - ID: {sample_id}")
        logger.log(f"Ground truth: {ground_truth} (CWE: {cwe_id})")

        t0 = time.time()
        try:
            prediction, score = predict_vulnerability(
                code, tokenizer, model, device, model_config
            )
            inference_time = time.time() - t0

            logger.log(f"Prediction: {'vulnerable' if prediction else 'safe'}"
                       f"  (score={score:.3f})")
            logger.log(f"Time:       {inference_time:.2f}s")
            logger.log(f"Correct:    {'YES' if prediction == ground_truth else 'NO'}")

            results.append({
                "sample_id": sample_id,
                "ground_truth": ground_truth,
                "prediction": prediction,
                "score": score,
                "cwe_id": cwe_id,
                "inference_time": inference_time,
                "unparseable": False,
                "correct": int(prediction == ground_truth),
            })

        except Exception as e:
            logger.log(f"ERROR: {e}")
            results.append({
                "sample_id": sample_id,
                "ground_truth": ground_truth,
                "prediction": None,
                "score": None,
                "cwe_id": cwe_id,
                "inference_time": time.time() - t0,
                "unparseable": True,
                "correct": 0,
            })

    total_time = time.time() - start_time

    # Save
    results_df = pd.DataFrame(results)
    results_path = os.path.join(output_dir, "predictions.csv")
    results_df.to_csv(results_path, index=False)
    logger.log(f"\nSaved to: {results_path}")

    # Metrics
    logger.log("\n" + "=" * 70)
    logger.log("METRICS")
    logger.log("=" * 70)
    valid = results_df[results_df["prediction"].notna()]
    if len(valid) > 0:
        from sklearn.metrics import precision_score, recall_score, f1_score
        gt, pred = valid["ground_truth"], valid["prediction"]
        p = precision_score(gt, pred, zero_division=0)
        r = recall_score(gt, pred, zero_division=0)
        f1 = f1_score(gt, pred, zero_division=0)
        acc = valid["correct"].mean()
        tp = int(((gt == 1) & (pred == 1)).sum())
        fp = int(((gt == 0) & (pred == 1)).sum())
        tn = int(((gt == 0) & (pred == 0)).sum())
        fn = int(((gt == 1) & (pred == 0)).sum())
        logger.log(f"Accuracy:  {acc:.3f}")
        logger.log(f"Precision: {p:.3f}")
        logger.log(f"Recall:    {r:.3f}")
        logger.log(f"F1:        {f1:.3f}")
        logger.log(f"TP={tp} FP={fp} TN={tn} FN={fn}")
        logger.log(f"FPR: {fp/(fp+tn):.3f}  FNR: {fn/(fn+tp):.3f}")

    logger.log(f"Total time:    {total_time/60:.1f} minutes")
    logger.log(f"Avg inference: {results_df['inference_time'].mean():.3f}s")
    logger.log(f"End time:      {datetime.now()}")
    logger.log("\n" + "=" * 70)
    logger.log("VULBERTA EXPERIMENT COMPLETE")
    logger.log("=" * 70)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=str,
                        default="experiments/devign_vs_llm/data/sample_data.csv")
    parser.add_argument("--output", type=str,
                        default="experiments/devign_vs_llm/results/vulberta")
    parser.add_argument("--max_samples", type=int, default=None)
    args = parser.parse_args()

    run_vulberta_experiment(
        data_path=args.data,
        output_dir=args.output,
        max_samples=args.max_samples,
    )
