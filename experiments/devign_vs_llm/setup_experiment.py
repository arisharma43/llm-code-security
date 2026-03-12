"""
Create stratified sample of 200 functions from CVEFixes C/C++ dataset
"""
import os
import sys
import pandas as pd
import argparse
from pathlib import Path

# Add parent directory to path to import from main codebase
sys.path.append(str(Path(__file__).parent.parent.parent))

import models.config as config

def create_stratified_sample(n_samples=200, random_state=42):
    """
    Create stratified sample ensuring balanced vulnerable/non-vulnerable split
    
    Args:
        n_samples: Total number of samples (default 200)
        random_state: Random seed for reproducibility
    
    Returns:
        DataFrame with selected samples
    """
    # Load CVEFixes C/C++ dataset
    data_path = os.path.join(config.config['DATA_DIR_PATH'], 
                             "CVEFixes_v1.0.7", 
                             "cvefixed_c_cpp_method.csv")
    
    if not os.path.exists(data_path):
        raise FileNotFoundError(f"Dataset not found: {data_path}")
    
    print(f"Loading dataset from: {data_path}")
    df = pd.read_csv(data_path)
    
    print(f"Total samples in dataset: {len(df)}")
    print(f"Vulnerable: {len(df[df['vul'] == True])}")
    print(f"Non-vulnerable: {len(df[df['vul'] == False])}")
    
    # Calculate samples per class
    samples_per_class = n_samples // 2
    
    # Sample vulnerable functions
    vulnerable_df = df[df['vul'] == True].sample(
        n=samples_per_class, 
        random_state=random_state
    )
    
    # Sample non-vulnerable functions
    safe_df = df[df['vul'] == False].sample(
        n=samples_per_class, 
        random_state=random_state
    )
    
    # Combine and shuffle
    sample_df = pd.concat([vulnerable_df, safe_df])
    sample_df = sample_df.sample(frac=1, random_state=random_state).reset_index(drop=True)
    
    print(f"\nStratified sample created:")
    print(f"Total: {len(sample_df)}")
    print(f"Vulnerable: {len(sample_df[sample_df['vul'] == True])}")
    print(f"Non-vulnerable: {len(sample_df[sample_df['vul'] == False])}")
    
    # Print CWE distribution
    if 'cwe_id' in sample_df.columns:
        cwe_counts = sample_df['cwe_id'].value_counts()
        print(f"\nCWE distribution (top 10):")
        print(cwe_counts.head(10))
    
    return sample_df

def save_experiment_data(sample_df, output_dir):
    """Save experiment data files"""
    os.makedirs(output_dir, exist_ok=True)
    
    # Save full sample data
    full_path = os.path.join(output_dir, 'sample_data.csv')
    sample_df.to_csv(full_path, index=False)
    print(f"\nSaved full sample data to: {full_path}")
    
    # Save just the IDs (for reference)
    ids_path = os.path.join(output_dir, 'sample_ids.csv')
    sample_df[['Unnamed: 0']].to_csv(ids_path, index=False)
    print(f"Saved sample IDs to: {ids_path}")
    
    # Save ground truth (for evaluation)
    ground_truth_cols = ['Unnamed: 0', 'vul', 'cwe_id']
    ground_truth_cols = [col for col in ground_truth_cols if col in sample_df.columns]
    
    gt_path = os.path.join(output_dir, 'ground_truth.csv')
    sample_df[ground_truth_cols].to_csv(gt_path, index=False)
    print(f"Saved ground truth to: {gt_path}")
    
    # Save code snippets (for Devign input)
    if 'code' in sample_df.columns:
        code_dir = os.path.join(output_dir, 'code_snippets')
        os.makedirs(code_dir, exist_ok=True)
        
        for idx, row in sample_df.iterrows():
            code_file = os.path.join(code_dir, f"{row['Unnamed: 0']}.c")
            with open(code_file, 'w', encoding='utf-8') as f:
                f.write(str(row['code']))
        
        print(f"Saved {len(sample_df)} code snippets to: {code_dir}")
    
    # Create results directories
    results_dir = os.path.join(os.path.dirname(output_dir), 'results')
    for method in ['devign', 'llm_basic', 'llm_cot']:
        method_dir = os.path.join(results_dir, method)
        os.makedirs(method_dir, exist_ok=True)
    print(f"\nCreated results directories in: {results_dir}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Create stratified sample for experiment')
    parser.add_argument('--n_samples', type=int, default=200,
                       help='Total number of samples (default: 200)')
    parser.add_argument('--random_state', type=int, default=42,
                       help='Random seed (default: 42)')
    parser.add_argument('--output_dir', type=str,
                       default='experiments/devign_vs_llm/data',
                       help='Output directory for experiment data')
    
    args = parser.parse_args()
    
    print("="*60)
    print("Creating Stratified Sample for Devign vs LLM Experiment")
    print("="*60)
    
    try:
        # Create sample
        sample_df = create_stratified_sample(
            n_samples=args.n_samples,
            random_state=args.random_state
        )
        
        # Save experiment files
        save_experiment_data(sample_df, args.output_dir)
        
        print("\n" + "="*60)
        print("Sample creation complete!")
        print("="*60)
        print("\nNext steps:")
        print("1. Run Devign on the code snippets in: experiments/devign_vs_llm/data/code_snippets/")
        print("2. Run LLM experiments:")
        print("   python experiments/devign_vs_llm/run_llm_basic.py")
        print("   python experiments/devign_vs_llm/run_llm_cot.py")
        
    except Exception as e:
        print(f"\nError: {e}")
        sys.exit(1)
