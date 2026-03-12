"""
Import Devign predictions into experiment format

This script helps you convert Devign's output format to the standard format
used by this experiment.
"""
import os
import sys
import pandas as pd
import argparse

def import_devign_predictions(
    devign_output_file,
    ground_truth_file='experiments/devign_vs_llm/data/ground_truth.csv',
    output_file='experiments/devign_vs_llm/results/devign/predictions.csv'
):
    """
    Import Devign predictions
    
    Args:
        devign_output_file: Path to Devign's prediction file
            Expected format: CSV with columns [sample_id, prediction, score]
            - sample_id: Sample identifier
            - prediction: 0 or 1 (0=safe, 1=vulnerable)
            - score: Confidence score (optional)
        
        ground_truth_file: Path to ground truth labels
        output_file: Where to save standardized predictions
    """
    print("="*70)
    print("IMPORTING DEVIGN PREDICTIONS")
    print("="*70)
    
    # Load Devign predictions
    print(f"\nLoading Devign predictions from: {devign_output_file}")
    devign_df = pd.read_csv(devign_output_file)
    
    required_cols = ['sample_id', 'prediction']
    if not all(col in devign_df.columns for col in required_cols):
        print(f"ERROR: Devign file must have columns: {required_cols}")
        print(f"Found columns: {list(devign_df.columns)}")
        return False
    
    print(f"Loaded {len(devign_df)} predictions")
    
    # Load ground truth
    print(f"\nLoading ground truth from: {ground_truth_file}")
    gt_df = pd.read_csv(ground_truth_file)
    
    # Merge with ground truth
    merged_df = pd.merge(
        devign_df,
        gt_df,
        left_on='sample_id',
        right_on='Unnamed: 0',
        how='inner'
    )
    
    print(f"Matched {len(merged_df)} samples with ground truth")
    
    # Standardize format
    output_df = pd.DataFrame({
        'sample_id': merged_df['sample_id'],
        'ground_truth': merged_df['vul'].astype(int),
        'prediction': merged_df['prediction'],
        'cwe_id': merged_df.get('cwe_id', 'unknown'),
        'inference_time': 0,  # Fill in if you have this data
        'unparseable': False,
        'correct': (merged_df['prediction'] == merged_df['vul'].astype(int)).astype(int)
    })
    
    # Add score if available
    if 'score' in devign_df.columns:
        output_df['score'] = merged_df['score']
    
    # Save
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    output_df.to_csv(output_file, index=False)
    
    print(f"\nSaved standardized predictions to: {output_file}")
    
    # Quick metrics
    accuracy = output_df['correct'].mean()
    print(f"\nQuick metrics:")
    print(f"  Accuracy: {accuracy:.3f}")
    print(f"  Total samples: {len(output_df)}")
    print(f"  Correct: {output_df['correct'].sum()}")
    
    print("\n" + "="*70)
    print("IMPORT COMPLETE")
    print("="*70)
    print("\nNext steps:")
    print("  1. Run LLM experiments:")
    print("     python experiments/devign_vs_llm/run_llm_basic.py")
    print("     python experiments/devign_vs_llm/run_llm_cot.py")
    print("  2. Analyze results:")
    print("     python experiments/devign_vs_llm/analyze_results.py")
    
    return True

def create_devign_template(output_file='devign_predictions_template.csv'):
    """Create a template CSV showing expected format"""
    template_df = pd.DataFrame({
        'sample_id': [1, 2, 3, 4, 5],
        'prediction': [1, 0, 1, 0, 1],
        'score': [0.85, 0.15, 0.92, 0.05, 0.78]  # Optional
    })
    
    template_df.to_csv(output_file, index=False)
    print(f"Created template file: {output_file}")
    print("\nExpected format:")
    print(template_df.to_string(index=False))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description='Import Devign predictions into experiment format'
    )
    
    parser.add_argument('--devign_file', type=str,
                       help='Path to Devign predictions CSV')
    parser.add_argument('--ground_truth', type=str,
                       default='experiments/devign_vs_llm/data/ground_truth.csv',
                       help='Path to ground truth file')
    parser.add_argument('--output', type=str,
                       default='experiments/devign_vs_llm/results/devign/predictions.csv',
                       help='Output file path')
    parser.add_argument('--create_template', action='store_true',
                       help='Create template CSV showing expected format')
    
    args = parser.parse_args()
    
    if args.create_template:
        create_devign_template()
    elif args.devign_file:
        import_devign_predictions(
            args.devign_file,
            args.ground_truth,
            args.output
        )
    else:
        parser.print_help()
        print("\nExamples:")
        print("  # Create template showing expected format")
        print("  python import_devign_results.py --create_template")
        print()
        print("  # Import Devign predictions")
        print("  python import_devign_results.py --devign_file /path/to/devign_output.csv")
