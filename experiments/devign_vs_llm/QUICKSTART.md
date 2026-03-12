# Devign vs LLM Experiment - Quick Start Guide

## Overview
This experiment compares Devign (GNN) with LLMs (CodeLlama) on vulnerability detection using CVEFixes C/C++ dataset.

## Quick Start

### 1. Create Stratified Sample (200 functions)
```bash
cd D:\Coding\secure-llm\secvul-llm-study
python experiments/devign_vs_llm/setup_experiment.py
```

**Output:**
- `experiments/devign_vs_llm/data/sample_data.csv` - Full sample with code
- `experiments/devign_vs_llm/data/ground_truth.csv` - Labels for evaluation
- `experiments/devign_vs_llm/data/code_snippets/` - Individual code files

### 2. Run Devign on Sample

**Option A: If you have Devign setup already:**
```bash
# Run Devign on code_snippets/ directory
# Export predictions to CSV with columns: sample_id, prediction, score (optional)

# Then import:
python experiments/devign_vs_llm/import_devign_results.py --devign_file /path/to/devign_output.csv
```

**Option B: Create template to understand format:**
```bash
python experiments/devign_vs_llm/import_devign_results.py --create_template
```

### 3. Run LLM Experiments

**Test run (5 samples, ~2-5 minutes):**
```bash
python experiments/devign_vs_llm/run_llm_basic.py --max_samples 5
python experiments/devign_vs_llm/run_llm_cot.py --max_samples 5
```

**Full run (200 samples, ~3-6 hours on GTX 1070):**
```bash
# Basic prompt (~1.5-3 hours)
python experiments/devign_vs_llm/run_llm_basic.py

# Chain-of-Thought prompt (~2-4 hours)
python experiments/devign_vs_llm/run_llm_cot.py
```

### 4. Analyze Results
```bash
python experiments/devign_vs_llm/analyze_results.py
```

**Output:**
- `experiments/devign_vs_llm/analysis/metrics_comparison.csv` - Performance table
- `experiments/devign_vs_llm/analysis/agreement_matrix.csv` - Method agreements
- `experiments/devign_vs_llm/analysis/cwe_breakdown.csv` - Per-CWE performance

## Timeline (GTX 1070)

| Step | Time | Notes |
|------|------|-------|
| Setup sample | 1 min | One-time |
| Run Devign | 5-10 min | Depends on your setup |
| LLM Basic (200) | 1.5-3 hours | ~30-50s per sample |
| LLM CoT (200) | 2-4 hours | ~40-70s per sample |
| Analysis | 5 min | Quick |
| **Total** | **4-7 hours** | Can run overnight |

## Directory Structure

```
experiments/devign_vs_llm/
├── README.md                     # Full documentation
├── QUICKSTART.md                 # This file
├── setup_experiment.py           # Create sample
├── run_llm_basic.py              # Run basic prompt
├── run_llm_cot.py                # Run CoT prompt
├── import_devign_results.py      # Import Devign predictions
├── analyze_results.py            # Compute metrics
├── prompts.py                    # Prompt templates
├── data/
│   ├── sample_data.csv           # 200 functions
│   ├── ground_truth.csv          # Labels
│   └── code_snippets/            # Code files
└── results/
    ├── devign/predictions.csv    # Devign predictions
    ├── llm_basic/predictions.csv # LLM basic predictions
    └── llm_cot/predictions.csv   # LLM CoT predictions
```

## Expected Results

Based on similar studies, expect:

| Method | Accuracy | F1 Score | Notes |
|--------|----------|----------|-------|
| Devign | 60-65% | 0.60-0.65 | Good on complex bugs |
| LLM Basic | 55-65% | 0.55-0.65 | Fast but less reasoning |
| LLM CoT | 60-70% | 0.60-0.70 | Better with explanations |

**Key insights to look for:**
- Agreement rate (how often methods agree)
- Complementary catches (one catches what other misses)
- CWE-specific strengths (which types each excels at)

## Troubleshooting

### "Cannot connect to Ollama"
```bash
# Start Ollama
ollama serve

# Verify model is pulled
ollama list

# Pull if needed
ollama pull codellama:13b-instruct
```

### "Dataset not found"
Make sure CVEFixes dataset is in:
`datasets/CVEFixes_v1.0.7/cvefixed_c_cpp_method.csv`

### "Out of memory"
Use 7B model instead:
```bash
python run_llm_basic.py --model ollama-codellama-7b
python run_llm_cot.py --model ollama-codellama-7b
```

### Running in batches
If you want to run in smaller batches:
```bash
# First 50
python run_llm_basic.py --max_samples 50 --output results/llm_basic_batch1

# Next 50
# Modify script to skip first 50, or manually merge CSVs later
```

## Tips for Best Results

1. **Start with test run** (5 samples) to verify everything works
2. **Run overnight** - Full experiment takes 4-7 hours
3. **Monitor progress** - Check log files in results directories
4. **Save Devign results** - Make sure Devign predictions are in correct format
5. **Compare CWE-specific performance** - Often more insightful than overall metrics

## Next Steps After Analysis

1. **Examine disagreements** - Look at samples where methods disagree
2. **Review CoT reasoning** - Read responses in `results/llm_cot/responses/`
3. **Identify complementary strengths** - Which CWEs does each method excel at?
4. **Consider ensemble** - Could combining methods improve results?

## Support

For issues:
1. Check experiment logs in `results/*/experiment.log`
2. Verify Ollama is running: `ollama ps`
3. Check GPU usage: `nvidia-smi`
4. See main documentation: `experiments/devign_vs_llm/README.md`
