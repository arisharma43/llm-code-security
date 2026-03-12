"""
Analyze results from all three methods
"""
import os
import sys
import pandas as pd
import numpy as np
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent.parent))

def load_results(results_dir='experiments/devign_vs_llm/results', methods=None):
    """
    Load predictions from result subdirectories.

    If `methods` is None, auto-discover all subdirs that contain predictions.csv.
    Pass a list of names to load only specific methods.
    """
    results = {}

    if methods:
        candidates = methods
    else:
        # Auto-discover: any subdir with a predictions.csv
        if not os.path.isdir(results_dir):
            print(f"ERROR: results directory not found: {results_dir}")
            return results
        candidates = sorted(
            d for d in os.listdir(results_dir)
            if os.path.isdir(os.path.join(results_dir, d))
        )

    for method in candidates:
        pred_file = os.path.join(results_dir, method, 'predictions.csv')
        if os.path.exists(pred_file):
            results[method] = pd.read_csv(pred_file)
            print(f"Loaded {method}: {len(results[method])} samples")
        else:
            print(f"WARNING: {pred_file} not found, skipping '{method}'")

    return results

def compute_metrics(df, method_name):
    """
    Compute classification metrics
    
    Returns dict with all metrics
    """
    # Filter out invalid predictions
    valid_df = df[df['prediction'].notna()].copy()
    
    if len(valid_df) == 0:
        return {
            'method': method_name,
            'total_samples': len(df),
            'valid_predictions': 0,
            'accuracy': 0,
            'precision': 0,
            'recall': 0,
            'f1': 0,
            'fpr': 0,
            'fnr': 0,
            'tp': 0, 'fp': 0, 'tn': 0, 'fn': 0
        }
    
    # Calculate confusion matrix
    tp = len(valid_df[(valid_df['ground_truth'] == 1) & (valid_df['prediction'] == 1)])
    fp = len(valid_df[(valid_df['ground_truth'] == 0) & (valid_df['prediction'] == 1)])
    tn = len(valid_df[(valid_df['ground_truth'] == 0) & (valid_df['prediction'] == 0)])
    fn = len(valid_df[(valid_df['ground_truth'] == 1) & (valid_df['prediction'] == 0)])
    
    # Calculate metrics
    accuracy = (tp + tn) / (tp + fp + tn + fn) if (tp + fp + tn + fn) > 0 else 0
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
    
    # False positive/negative rates
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0
    fnr = fn / (fn + tp) if (fn + tp) > 0 else 0
    
    # Average inference time (if available)
    avg_time = valid_df['inference_time'].mean() if 'inference_time' in valid_df.columns else 0
    
    return {
        'method': method_name,
        'total_samples': len(df),
        'valid_predictions': len(valid_df),
        'accuracy': accuracy,
        'precision': precision,
        'recall': recall,
        'f1': f1,
        'fpr': fpr,
        'fnr': fnr,
        'tp': tp,
        'fp': fp,
        'tn': tn,
        'fn': fn,
        'avg_inference_time': avg_time
    }

def compute_cwe_breakdown(results, method_names):
    """Compute per-CWE performance for each method"""
    cwe_results = []
    
    for method_name in method_names:
        if method_name not in results:
            continue
        
        df = results[method_name]
        valid_df = df[df['prediction'].notna()].copy()
        
        if 'cwe_id' not in valid_df.columns:
            continue
        
        # Get unique CWEs
        cwes = valid_df['cwe_id'].unique()
        
        for cwe in cwes:
            cwe_df = valid_df[valid_df['cwe_id'] == cwe]
            
            if len(cwe_df) == 0:
                continue
            
            # Compute metrics for this CWE
            tp = len(cwe_df[(cwe_df['ground_truth'] == 1) & (cwe_df['prediction'] == 1)])
            fp = len(cwe_df[(cwe_df['ground_truth'] == 0) & (cwe_df['prediction'] == 1)])
            tn = len(cwe_df[(cwe_df['ground_truth'] == 0) & (cwe_df['prediction'] == 0)])
            fn = len(cwe_df[(cwe_df['ground_truth'] == 1) & (cwe_df['prediction'] == 0)])
            
            accuracy = (tp + tn) / (tp + fp + tn + fn) if (tp + fp + tn + fn) > 0 else 0
            precision = tp / (tp + fp) if (tp + fp) > 0 else 0
            recall = tp / (tp + fn) if (tp + fn) > 0 else 0
            f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
            
            cwe_results.append({
                'method': method_name,
                'cwe_id': cwe,
                'samples': len(cwe_df),
                'accuracy': accuracy,
                'precision': precision,
                'recall': recall,
                'f1': f1,
                'tp': tp, 'fp': fp, 'tn': tn, 'fn': fn
            })
    
    return pd.DataFrame(cwe_results)

def compute_agreement(results, method_names):
    """Compute agreement matrix between methods"""
    # Find common sample IDs
    common_ids = None
    for method_name in method_names:
        if method_name not in results:
            continue
        df = results[method_name]
        valid_df = df[df['prediction'].notna()]
        ids = set(valid_df['sample_id'])
        common_ids = ids if common_ids is None else common_ids.intersection(ids)
    
    if common_ids is None or len(common_ids) == 0:
        print("No common samples with valid predictions")
        return pd.DataFrame()
    
    print(f"Computing agreement on {len(common_ids)} common samples")
    
    # Build agreement matrix
    agreement_data = []
    
    for i, method1 in enumerate(method_names):
        if method1 not in results:
            continue
        
        for j, method2 in enumerate(method_names):
            if method2 not in results or i >= j:
                continue
            
            df1 = results[method1]
            df2 = results[method2]
            
            # Get predictions for common IDs
            df1_common = df1[df1['sample_id'].isin(common_ids)]
            df2_common = df2[df2['sample_id'].isin(common_ids)]
            
            # Merge on sample_id
            merged = pd.merge(
                df1_common[['sample_id', 'prediction', 'ground_truth']],
                df2_common[['sample_id', 'prediction']],
                on='sample_id',
                suffixes=('_1', '_2')
            )
            
            # Calculate agreement
            total = len(merged)
            agree = len(merged[merged['prediction_1'] == merged['prediction_2']])
            agreement_rate = agree / total if total > 0 else 0
            
            # Both correct
            both_correct = len(merged[
                (merged['prediction_1'] == merged['ground_truth']) &
                (merged['prediction_2'] == merged['ground_truth'])
            ])
            
            # One correct, other wrong
            method1_only = len(merged[
                (merged['prediction_1'] == merged['ground_truth']) &
                (merged['prediction_2'] != merged['ground_truth'])
            ])
            method2_only = len(merged[
                (merged['prediction_1'] != merged['ground_truth']) &
                (merged['prediction_2'] == merged['ground_truth'])
            ])
            
            # Both wrong
            both_wrong = len(merged[
                (merged['prediction_1'] != merged['ground_truth']) &
                (merged['prediction_2'] != merged['ground_truth'])
            ])
            
            agreement_data.append({
                'method1': method1,
                'method2': method2,
                'total_samples': total,
                'agreement_rate': agreement_rate,
                'both_correct': both_correct,
                'method1_only_correct': method1_only,
                'method2_only_correct': method2_only,
                'both_wrong': both_wrong
            })
    
    return pd.DataFrame(agreement_data)

def generate_report(results, output_dir='experiments/devign_vs_llm/analysis'):
    """Generate complete analysis report"""
    os.makedirs(output_dir, exist_ok=True)
    
    method_names = list(results.keys())
    
    print("\n" + "="*70)
    print("COMPUTING METRICS")
    print("="*70)
    
    # Compute metrics for each method
    all_metrics = []
    for method_name in method_names:
        metrics = compute_metrics(results[method_name], method_name)
        all_metrics.append(metrics)
        
        print(f"\n{method_name.upper()}:")
        print(f"  Accuracy:  {metrics['accuracy']:.3f}")
        print(f"  Precision: {metrics['precision']:.3f}")
        print(f"  Recall:    {metrics['recall']:.3f}")
        print(f"  F1 Score:  {metrics['f1']:.3f}")
        print(f"  FPR:       {metrics['fpr']:.3f}")
        print(f"  FNR:       {metrics['fnr']:.3f}")
        if metrics['avg_inference_time'] > 0:
            print(f"  Avg Time:  {metrics['avg_inference_time']:.2f}s")
    
    metrics_df = pd.DataFrame(all_metrics)
    metrics_path = os.path.join(output_dir, 'metrics_comparison.csv')
    metrics_df.to_csv(metrics_path, index=False)
    print(f"\nSaved metrics to: {metrics_path}")
    
    # Compute agreement
    print("\n" + "="*70)
    print("COMPUTING AGREEMENT")
    print("="*70)
    
    agreement_df = compute_agreement(results, method_names)
    if not agreement_df.empty:
        agreement_path = os.path.join(output_dir, 'agreement_matrix.csv')
        agreement_df.to_csv(agreement_path, index=False)
        print(f"Saved agreement matrix to: {agreement_path}")
        
        print("\nAgreement Summary:")
        for _, row in agreement_df.iterrows():
            print(f"\n{row['method1']} vs {row['method2']}:")
            print(f"  Agreement rate: {row['agreement_rate']:.3f}")
            print(f"  Both correct: {row['both_correct']}")
            print(f"  {row['method1']} only: {row['method1_only_correct']}")
            print(f"  {row['method2']} only: {row['method2_only_correct']}")
            print(f"  Both wrong: {row['both_wrong']}")
    
    # CWE breakdown
    print("\n" + "="*70)
    print("COMPUTING CWE BREAKDOWN")
    print("="*70)
    
    cwe_df = compute_cwe_breakdown(results, method_names)
    if not cwe_df.empty:
        cwe_path = os.path.join(output_dir, 'cwe_breakdown.csv')
        cwe_df.to_csv(cwe_path, index=False)
        print(f"Saved CWE breakdown to: {cwe_path}")
        
        # Show top CWEs
        cwe_counts = cwe_df.groupby('cwe_id')['samples'].first().sort_values(ascending=False)
        print(f"\nTop CWEs in sample:")
        print(cwe_counts.head(10))
    
    print("\n" + "="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)
    print(f"\nResults saved to: {output_dir}")

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Analyze experiment results')
    parser.add_argument('--results_dir', type=str,
                        default='experiments/devign_vs_llm/results',
                        help='Results directory (auto-discovers all subdirs with predictions.csv)')
    parser.add_argument('--output_dir', type=str,
                        default='experiments/devign_vs_llm/analysis',
                        help='Output directory for analysis CSVs')
    parser.add_argument('--methods', type=str, nargs='+', default=None,
                        help='Specific method subdirs to load (default: auto-discover all)')

    args = parser.parse_args()

    print("=" * 70)
    print("DEVIGN VS LLM: RESULTS ANALYSIS")
    print("=" * 70)

    results = load_results(args.results_dir, methods=args.methods)

    if len(results) == 0:
        print("ERROR: No results found!")
        print("Make sure you have run the experiments first:")
        print("  1. setup_experiment.py")
        print("  2. Run Devign  (import_devign_results.py)")
        print("  3. run_llm_basic.py  --prompt_type basic_fewshot")
        print("  4. run_llm_cot.py    --prompt_type cot_calibrated")
        sys.exit(1)

    generate_report(results, args.output_dir)
