# Devign vs LLM Comparison Experiment

## Research Question
Which approach is more effective for detecting vulnerabilities: classical GNNs (Devign) or LLMs (CodeLlama)?

## Experiment Design

### Dataset
- **Source**: CVEFixes C/C++ methods
- **Size**: 200 functions (stratified random sample)
  - 100 vulnerable functions
  - 100 non-vulnerable functions
- **Why**: Real-world vulnerabilities, matches Devign's training domain

### Experimental Conditions

1. **Devign (Baseline)**
   - Model: Pre-trained Devign GNN
   - Input: Code Property Graphs (AST + CFG + DFG)
   - Output: Binary classification (threshold = 0.5)

2. **LLM Basic Prompt**
   - Model: CodeLlama-13B (via Ollama)
   - Prompt: Simple yes/no question
   - Output: Binary classification

3. **LLM Chain-of-Thought (CoT)**
   - Model: CodeLlama-13B (via Ollama)
   - Prompt: Step-by-step reasoning
   - Output: Binary classification with explanation

### Metrics

**Primary:**
- Accuracy, Precision, Recall, F1 Score

**Secondary:**
- False Positive Rate (FPR)
- False Negative Rate (FNR)
- Inference Time

**Qualitative:**
- Agreement Rate between methods
- Complementary catches
- CWE-specific performance

## Directory Structure

```
experiments/devign_vs_llm/
├── README.md                  # This file
├── setup_experiment.py        # Create stratified sample
├── run_llm_basic.py          # Run LLM with basic prompt
├── run_llm_cot.py            # Run LLM with CoT prompt
├── import_devign_results.py  # Import Devign predictions
├── analyze_results.py        # Compute all metrics
├── compare_methods.py        # Cross-method comparison
├── prompts.py                # Prompt templates
├── data/
│   ├── sample_ids.csv        # Selected 200 sample IDs
│   └── ground_truth.csv      # Labels for evaluation
├── results/
│   ├── devign/               # Devign predictions
│   ├── llm_basic/            # LLM basic predictions
│   └── llm_cot/              # LLM CoT predictions
└── analysis/
    ├── metrics_comparison.csv
    ├── agreement_matrix.csv
    ├── cwe_breakdown.csv
    └── visualizations/
```

## Running the Experiment

### Step 1: Create Stratified Sample (200 functions)
```bash
python experiments/devign_vs_llm/setup_experiment.py --n_samples 200
```

### Step 2: Run Devign on Sample
```bash
# Use your existing Devign setup
# Export results to: experiments/devign_vs_llm/results/devign/predictions.csv
```

### Step 3: Run LLM Experiments
```bash
# Basic prompt
python experiments/devign_vs_llm/run_llm_basic.py

# Chain-of-Thought prompt
python experiments/devign_vs_llm/run_llm_cot.py
```

### Step 4: Analyze Results
```bash
python experiments/devign_vs_llm/analyze_results.py
python experiments/devign_vs_llm/compare_methods.py
```

## Expected Timeline

| Task | Time (GTX 1070) |
|------|-----------------|
| Create sample | 1 min |
| Run Devign | 5-10 min |
| Run LLM Basic (200 samples) | 1.5-3 hours |
| Run LLM CoT (200 samples) | 2-4 hours |
| Analysis | 5 min |
| **Total** | **4-7 hours** |

## Hardware Requirements

- **GPU**: GTX 1070 or better (for Ollama)
- **RAM**: 16GB+ recommended
- **Disk**: 5GB for models + results

## Output

Final analysis produces:
- `metrics_comparison.csv` - Performance metrics table
- `agreement_matrix.csv` - Method agreement analysis
- `cwe_breakdown.csv` - Per-CWE performance
- Confusion matrices and visualizations
