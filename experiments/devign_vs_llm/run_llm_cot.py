"""
Run LLM experiment with COT or CALIBRATED-COT prompt.

Prompt types
------------
cot            original CoT (known to collapse to "Yes" for ~93% of samples)
cot_calibrated CoT with both vulnerable + safe calibration examples (recommended)

Usage examples
--------------
# Validate 10 balanced samples with the calibrated CoT prompt
python experiments/devign_vs_llm/run_llm_cot.py --prompt_type cot_calibrated --max_samples 10

# Full overnight run (all 200 samples)
python experiments/devign_vs_llm/run_llm_cot.py --prompt_type cot_calibrated

# Try qwen2.5-coder
python experiments/devign_vs_llm/run_llm_cot.py --prompt_type cot_calibrated --model ollama-qwen-coder-7b
"""
import os
import sys
import pandas as pd
import time
from pathlib import Path
from datetime import datetime

sys.path.append(str(Path(__file__).parent.parent.parent))

from models.ollama_llm import OllamaModel
from utils.mylogger import MyLogger
from experiments.devign_vs_llm.prompts import get_prompt, get_parser

_OUTPUT_SUFFIX = {
    'cot':            'llm_cot',
    'cot_calibrated': 'llm_cot_calibrated',
}


def run_llm_cot_experiment(
    data_path='experiments/devign_vs_llm/data/sample_data.csv',
    output_dir=None,
    model_name='ollama-codellama-13b',
    prompt_type='cot_calibrated',
    max_samples=None,
):
    """
    Run LLM experiment with CoT or calibrated CoT prompt.

    Args:
        data_path:   Path to sample data CSV
        output_dir:  Output directory (auto-derived from prompt_type if None)
        model_name:  Ollama model key (see models/ollama_llm.py)
        prompt_type: 'cot' or 'cot_calibrated'
        max_samples: Limit to N balanced samples (for quick validation)
    """
    if prompt_type not in _OUTPUT_SUFFIX:
        raise ValueError(f"prompt_type must be one of {list(_OUTPUT_SUFFIX)}; got '{prompt_type}'")

    if output_dir is None:
        output_dir = f"experiments/devign_vs_llm/results/{_OUTPUT_SUFFIX[prompt_type]}"

    os.makedirs(output_dir, exist_ok=True)

    log_file = os.path.join(output_dir, 'experiment.log')
    logger = MyLogger(log_file)
    parse_response = get_parser(prompt_type)

    logger.log("=" * 70)
    logger.log(f"LLM CHAIN-OF-THOUGHT EXPERIMENT  [prompt_type={prompt_type}]")
    logger.log("=" * 70)
    logger.log(f"Start time:   {datetime.now()}")
    logger.log(f"Model:        {model_name}")
    logger.log(f"Prompt type:  {prompt_type}")
    logger.log(f"Data:         {data_path}")
    logger.log(f"Output:       {output_dir}")

    # Load data
    logger.log("\nLoading sample data...")
    df = pd.read_csv(data_path)

    if max_samples:
        n_each = max_samples // 2
        vul_rows = df[df['vul']].head(n_each)
        safe_rows = df[~df['vul']].head(n_each)
        df = pd.concat([vul_rows, safe_rows]).sample(
            frac=1, random_state=42
        ).reset_index(drop=True)
        logger.log(f"Limited to {len(df)} balanced samples for validation")

    logger.log(f"Total samples: {len(df)}")
    logger.log(f"Vulnerable:    {df['vul'].sum()}")
    logger.log(f"Safe:          {(~df['vul']).sum()}")

    # Initialize model (CoT needs more tokens for the reasoning)
    logger.log("\nInitializing Ollama model...")
    model = OllamaModel(model_name, logger, temperature=0.01, max_new_tokens=1024)

    logger.log("\nRunning predictions...")
    logger.log("-" * 70)

    results = []
    start_time = time.time()

    for i, (_, row) in enumerate(df.iterrows()):
        sample_id    = row['Unnamed: 0']
        code         = str(row['code'])
        ground_truth = int(row['vul'])
        cwe_id       = row.get('cwe_id', 'unknown')

        logger.log(f"\nSample {i+1}/{len(df)} - ID: {sample_id}")
        logger.log(f"Ground truth: {ground_truth} (CWE: {cwe_id})")
        logger.log(f"Code length:  {len(code)} chars")

        prompt       = get_prompt(prompt_type, code)
        sample_start = time.time()

        try:
            response       = model.predict(prompt)
            prediction     = parse_response(response)
            inference_time = time.time() - sample_start

            if prediction is None:
                logger.log(f"WARNING: Unparseable response excerpt: {response[:300]}...")
                prediction  = 0
                unparseable = True
            else:
                unparseable = False

            logger.log(f"Prediction: {'YES (vulnerable)' if prediction else 'NO (safe)'}")
            logger.log(f"Time:       {inference_time:.2f}s")
            logger.log(f"Correct:    {'YES' if prediction == ground_truth else 'NO'}")

            results.append({
                'sample_id':      sample_id,
                'ground_truth':   ground_truth,
                'prediction':     prediction,
                'cwe_id':         cwe_id,
                'response':       response,
                'inference_time': inference_time,
                'unparseable':    unparseable,
                'correct':        int(prediction == ground_truth),
            })

            # Save individual reasoning file (qualitative analysis)
            response_dir  = os.path.join(output_dir, 'responses')
            os.makedirs(response_dir, exist_ok=True)
            response_file = os.path.join(response_dir, f"{sample_id}.txt")
            with open(response_file, 'w', encoding='utf-8') as f:
                f.write(f"Sample ID:    {sample_id}\n")
                f.write(f"Ground Truth: {ground_truth} (CWE: {cwe_id})\n")
                f.write(f"Prediction:   {prediction}\n")
                f.write(f"Correct:      {prediction == ground_truth}\n")
                f.write(f"\n{'=' * 70}\nREASONING:\n{'=' * 70}\n\n")
                f.write(response)

        except Exception as e:
            logger.log(f"ERROR: {e}")
            results.append({
                'sample_id':      sample_id,
                'ground_truth':   ground_truth,
                'prediction':     None,
                'cwe_id':         cwe_id,
                'response':       f"ERROR: {e}",
                'inference_time': time.time() - sample_start,
                'unparseable':    True,
                'correct':        0,
            })

    total_time = time.time() - start_time

    # Save results
    logger.log("\n" + "=" * 70)
    logger.log("SAVING RESULTS")
    logger.log("=" * 70)

    results_df   = pd.DataFrame(results)
    results_path = os.path.join(output_dir, 'predictions.csv')
    results_df.to_csv(results_path, index=False)
    logger.log(f"Saved predictions to:  {results_path}")
    logger.log(f"Saved reasoning files: {output_dir}/responses/")

    # Quick metrics
    logger.log("\n" + "=" * 70)
    logger.log("QUICK METRICS")
    logger.log("=" * 70)

    valid = results_df[results_df['prediction'].notna()]
    if len(valid) > 0:
        from sklearn.metrics import precision_score, recall_score, f1_score
        try:
            gt, pred = valid['ground_truth'], valid['prediction']
            p = precision_score(gt, pred, zero_division=0)
            r = recall_score(gt, pred, zero_division=0)
            f1 = f1_score(gt, pred, zero_division=0)
            acc = valid['correct'].mean()
            yes_count = int(valid['prediction'].sum())
            logger.log(f"Accuracy:      {acc:.3f}")
            logger.log(f"Precision:     {p:.3f}")
            logger.log(f"Recall:        {r:.3f}")
            logger.log(f"F1:            {f1:.3f}")
            logger.log(
                f"Predicted YES: {yes_count}/{len(valid)}"
                f"  ({100*yes_count/len(valid):.1f}%)"
            )
        except ImportError:
            logger.log(f"Accuracy: {valid['correct'].mean():.3f}")

    logger.log(f"Total samples:     {len(results_df)}")
    logger.log(f"Valid predictions: {len(valid)}")
    logger.log(f"Unparseable:       {results_df['unparseable'].sum()}")
    logger.log(f"Avg inference:     {results_df['inference_time'].mean():.2f}s")
    logger.log(f"Total time:        {total_time/60:.1f} minutes")
    logger.log(f"End time:          {datetime.now()}")

    logger.log("\n" + "=" * 70)
    logger.log("EXPERIMENT COMPLETE")
    logger.log("=" * 70)
    logger.log("\nNext step: Analyze all results")
    logger.log("  python experiments/devign_vs_llm/analyze_results.py")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Run LLM Chain-of-Thought Experiment')
    parser.add_argument('--data', type=str,
                        default='experiments/devign_vs_llm/data/sample_data.csv')
    parser.add_argument('--output', type=str, default=None,
                        help='Output dir (auto-derived from prompt_type if omitted)')
    parser.add_argument('--model', type=str, default='ollama-codellama-13b')
    parser.add_argument('--prompt_type', type=str, default='cot_calibrated',
                        choices=['cot', 'cot_calibrated'],
                        help='Prompt variant to use (default: cot_calibrated)')
    parser.add_argument('--max_samples', type=int, default=None,
                        help='Limit to N balanced samples for quick validation')

    args = parser.parse_args()

    run_llm_cot_experiment(
        data_path=args.data,
        output_dir=args.output,
        model_name=args.model,
        prompt_type=args.prompt_type,
        max_samples=args.max_samples,
    )
