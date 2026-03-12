"""
Batch runner for all improved prompt experiments.

Runs sequentially so Ollama isn't overloaded:
  1. basic_fewshot   - codellama:13b  (~2 hours, 200 samples)
  2. cot_calibrated  - codellama:13b  (~4 hours, 200 samples)
  3. basic_fewshot   - qwen2.5-coder  (~2 hours, 200 samples)

Then re-runs analyze_results.py across all result folders.

Usage:
    python experiments/devign_vs_llm/run_all_improved.py
    python experiments/devign_vs_llm/run_all_improved.py --skip_basic  # start from CoT
"""
import os
import sys
import time
import argparse
from pathlib import Path
from datetime import datetime

sys.path.append(str(Path(__file__).parent.parent.parent))

from experiments.devign_vs_llm.run_llm_basic import run_llm_basic_experiment
from experiments.devign_vs_llm.run_llm_cot import run_llm_cot_experiment
from experiments.devign_vs_llm.analyze_results import load_results, generate_report

RUNS = [
    {
        "label": "basic_fewshot / codellama:13b",
        "fn": run_llm_basic_experiment,
        "kwargs": {
            "model_name": "ollama-codellama-13b",
            "prompt_type": "basic_fewshot",
        },
        "flag": "skip_basic",
    },
    {
        "label": "cot_calibrated / codellama:13b",
        "fn": run_llm_cot_experiment,
        "kwargs": {
            "model_name": "ollama-codellama-13b",
            "prompt_type": "cot_calibrated",
        },
        "flag": "skip_cot",
    },
    {
        "label": "basic_fewshot / qwen2.5-coder:7b",
        "fn": run_llm_basic_experiment,
        "kwargs": {
            "model_name": "ollama-qwen-coder-7b",
            "prompt_type": "basic_fewshot",
            "output_dir": "experiments/devign_vs_llm/results/llm_basic_fewshot_qwen",
        },
        "flag": "skip_qwen",
    },
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip_basic", action="store_true",
                        help="Skip basic_fewshot codellama run")
    parser.add_argument("--skip_cot", action="store_true",
                        help="Skip cot_calibrated run")
    parser.add_argument("--skip_qwen", action="store_true",
                        help="Skip qwen2.5-coder run")
    parser.add_argument("--data", type=str,
                        default="experiments/devign_vs_llm/data/sample_data.csv")
    args = parser.parse_args()

    overall_start = time.time()
    print("=" * 70)
    print("OVERNIGHT BATCH RUN - ALL IMPROVED PROMPTS")
    print("=" * 70)
    print(f"Started: {datetime.now()}")
    print()

    completed = []
    for run in RUNS:
        if getattr(args, run["flag"], False):
            print(f"[SKIP] {run['label']}")
            continue

        print(f"\n{'=' * 70}")
        print(f"[RUN] {run['label']}")
        print(f"{'=' * 70}")
        t0 = time.time()

        try:
            run["fn"](data_path=args.data, **run["kwargs"])
            elapsed = (time.time() - t0) / 60
            print(f"\n[DONE] {run['label']} — {elapsed:.1f} minutes")
            completed.append(run["label"])
        except Exception as e:
            print(f"\n[ERROR] {run['label']}: {e}")

    # Final analysis
    print(f"\n{'=' * 70}")
    print("FINAL ANALYSIS ACROSS ALL METHODS")
    print(f"{'=' * 70}")
    results = load_results("experiments/devign_vs_llm/results")
    if results:
        generate_report(results, "experiments/devign_vs_llm/analysis")

    total_mins = (time.time() - overall_start) / 60
    print(f"\nAll runs complete in {total_mins:.1f} minutes.")
    print(f"Completed: {', '.join(completed)}")


if __name__ == "__main__":
    main()
