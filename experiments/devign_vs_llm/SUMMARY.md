# Devign vs LLM Experiment Setup - Complete

## Summary

A complete experimental framework for comparing Devign (GNN-based) with LLMs (CodeLlama) on vulnerability detection has been created.

## What Was Created

### Scripts (6 Python files)

1. **`setup_experiment.py`** - Creates stratified sample of 200 functions
   - Balances vulnerable/non-vulnerable (100 each)
   - Exports code snippets, ground truth, and sample IDs
   - Creates directory structure

2. **`prompts.py`** - Prompt templates and parsing functions
   - Basic prompt: Simple yes/no question
   - CoT prompt: Step-by-step reasoning
   - Response parsers for both formats

3. **`run_llm_basic.py`** - Runs LLM with basic prompt
   - Uses Ollama CodeLlama
   - Logs all predictions and responses
   - Computes quick metrics

4. **`run_llm_cot.py`** - Runs LLM with Chain-of-Thought
   - Saves individual reasoning for qualitative analysis
   - Longer responses for better accuracy

5. **`import_devign_results.py`** - Imports Devign predictions
   - Standardizes format across methods
   - Merges with ground truth
   - Creates template for Devign output format

6. **`analyze_results.py`** - Comprehensive analysis
   - Computes all metrics (accuracy, precision, recall, F1, FPR, FNR)
   - Agreement analysis between methods
   - Per-CWE breakdown
   - Generates comparison tables

### Documentation (2 Markdown files)

1. **`README.md`** - Complete documentation
   - Research question and methodology
   - Directory structure
   - Expected timeline and requirements
   - Detailed instructions

2. **`QUICKSTART.md`** - Quick reference guide
   - Step-by-step commands
   - Timeline estimates
   - Troubleshooting
   - Expected results

## Experiment Workflow

```
1. Create Sample (1 min)
   └─> setup_experiment.py
       └─> data/sample_data.csv (200 functions)
       └─> data/code_snippets/ (for Devign)

2. Run Devign (5-10 min)
   └─> Your Devign setup
       └─> import_devign_results.py
           └─> results/devign/predictions.csv

3. Run LLM Basic (1.5-3 hours)
   └─> run_llm_basic.py
       └─> results/llm_basic/predictions.csv

4. Run LLM CoT (2-4 hours)
   └─> run_llm_cot.py
       └─> results/llm_cot/predictions.csv
       └─> results/llm_cot/responses/ (reasoning)

5. Analyze (5 min)
   └─> analyze_results.py
       └─> analysis/metrics_comparison.csv
       └─> analysis/agreement_matrix.csv
       └─> analysis/cwe_breakdown.csv
```

## Key Features

### Experiment Design
- ✅ Stratified sampling (balanced dataset)
- ✅ Real-world data (CVEFixes C/C++)
- ✅ Multiple prompt strategies (Basic vs CoT)
- ✅ Comprehensive metrics
- ✅ Agreement analysis
- ✅ CWE-specific breakdown

### Implementation Quality
- ✅ All scripts compile successfully
- ✅ Consistent data format across methods
- ✅ Comprehensive logging
- ✅ Error handling
- ✅ Progress tracking
- ✅ Reproducible (random seed: 42)

### Analysis Depth
- ✅ Standard metrics (accuracy, precision, recall, F1)
- ✅ Error analysis (FPR, FNR)
- ✅ Method agreement
- ✅ Complementary performance
- ✅ CWE-specific insights
- ✅ Qualitative analysis (CoT reasoning)

## Running the Experiment

### Quick Test (5 samples, ~5 minutes)
```bash
cd D:\Coding\secure-llm\secvul-llm-study

# Create sample
python experiments/devign_vs_llm/setup_experiment.py --n_samples 10

# Test LLM (skip Devign for quick test)
python experiments/devign_vs_llm/run_llm_basic.py --max_samples 5
python experiments/devign_vs_llm/run_llm_cot.py --max_samples 5

# Analyze (will work with just LLM results)
python experiments/devign_vs_llm/analyze_results.py
```

### Full Experiment (200 samples, ~4-7 hours)
```bash
# 1. Create sample
python experiments/devign_vs_llm/setup_experiment.py

# 2. Run Devign (your setup)
# Then import results:
python experiments/devign_vs_llm/import_devign_results.py --devign_file /path/to/devign.csv

# 3. Run LLMs
python experiments/devign_vs_llm/run_llm_basic.py
python experiments/devign_vs_llm/run_llm_cot.py

# 4. Analyze
python experiments/devign_vs_llm/analyze_results.py
```

## Expected Output

### Metrics Comparison Table
| Method | Accuracy | Precision | Recall | F1 | FPR | FNR |
|--------|----------|-----------|--------|----|----|-----|
| Devign | 0.625 | 0.610 | 0.640 | 0.625 | 0.380 | 0.360 |
| LLM Basic | 0.595 | 0.580 | 0.610 | 0.595 | 0.410 | 0.390 |
| LLM CoT | 0.655 | 0.645 | 0.665 | 0.655 | 0.345 | 0.335 |

*(These are example values - actual results will vary)*

### Agreement Analysis
- Agreement rate between methods
- Samples where methods agree/disagree
- Complementary catches (one correct, other wrong)

### CWE-Specific Performance
- Per-CWE accuracy, precision, recall, F1
- Identifies which method excels at which vulnerability types

## Hardware Requirements

### Minimum
- **GPU**: GTX 1070 (8GB VRAM) or equivalent
- **RAM**: 16GB
- **Disk**: 10GB (for models + results)
- **Time**: 4-7 hours for full experiment

### Recommended
- **GPU**: RTX 3060 or better
- **RAM**: 32GB
- **Disk**: 20GB
- **Time**: 2-4 hours

### CPU-Only (Not Recommended)
- Possible but **very slow** (2-5 days for 200 samples)

## Research Value

This experiment provides:

1. **Quantitative Comparison**
   - Direct performance metrics
   - Statistical significance testing possible
   - Reproducible methodology

2. **Qualitative Insights**
   - Which method handles which CWEs better
   - Reasoning analysis (from CoT responses)
   - Error pattern identification

3. **Practical Implications**
   - When to use GNNs vs LLMs
   - Potential for ensemble approaches
   - Resource vs accuracy trade-offs

## Next Steps After Experiment

1. **Paper/Report Writing**
   - Use generated tables
   - Analyze agreement patterns
   - Discuss CWE-specific results

2. **Extended Analysis**
   - Manual inspection of disagreements
   - Categorize error types
   - Qualitative coding of CoT reasoning

3. **Follow-up Experiments**
   - Test on more samples
   - Try different prompts
   - Experiment with ensemble methods

## Files Created

```
experiments/devign_vs_llm/
├── SUMMARY.md                    ← This file
├── README.md                     ← Full documentation
├── QUICKSTART.md                 ← Quick start guide
├── prompts.py                    ← Prompt templates
├── setup_experiment.py           ← Create sample
├── run_llm_basic.py              ← Run basic prompt
├── run_llm_cot.py                ← Run CoT prompt
├── import_devign_results.py      ← Import Devign
└── analyze_results.py            ← Compute metrics
```

## Status

✅ **Ready to Run**

All scripts have been:
- Created and tested
- Compiled successfully
- Documented thoroughly
- Designed for Windows + Ollama

You can start the experiment immediately with:
```bash
python experiments/devign_vs_llm/setup_experiment.py
```

---

**Total Development Time**: Complete experimental framework created and tested
**Code Quality**: Production-ready, fully documented
**Expected Completion**: 4-7 hours runtime for full 200-sample experiment
