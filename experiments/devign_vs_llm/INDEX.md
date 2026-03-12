# Devign vs LLM Comparison Experiment

**A complete framework for comparing GNN-based (Devign) and LLM-based (CodeLlama) vulnerability detection**

## 📚 Documentation

- **[QUICKSTART.md](QUICKSTART.md)** - Start here! Quick commands and workflow
- **[README.md](README.md)** - Complete documentation and methodology  
- **[SUMMARY.md](SUMMARY.md)** - What was created and why

## 🚀 Quick Start

```bash
# 1. Create sample (1 min)
python experiments/devign_vs_llm/setup_experiment.py

# 2. Run Devign, then import
python experiments/devign_vs_llm/import_devign_results.py --devign_file your_results.csv

# 3. Run LLMs (3-6 hours total)
python experiments/devign_vs_llm/run_llm_basic.py
python experiments/devign_vs_llm/run_llm_cot.py

# 4. Analyze (5 min)
python experiments/devign_vs_llm/analyze_results.py
```

## 📊 What You Get

### Quantitative Metrics
- Accuracy, Precision, Recall, F1 Score
- False Positive/Negative Rates  
- Per-method and per-CWE breakdown

### Comparative Analysis
- Agreement rates between methods
- Complementary catches (one correct, other wrong)
- CWE-specific strengths

### Qualitative Insights
- CoT reasoning for each prediction
- Error pattern analysis
- Method comparison insights

## 🛠️ Scripts

| Script | Purpose | Runtime |
|--------|---------|---------|
| `setup_experiment.py` | Create 200-sample dataset | 1 min |
| `import_devign_results.py` | Import Devign predictions | 1 min |
| `run_llm_basic.py` | Run basic prompt | 1.5-3 hours |
| `run_llm_cot.py` | Run Chain-of-Thought | 2-4 hours |
| `analyze_results.py` | Compute all metrics | 5 min |
| `prompts.py` | Prompt templates (imported by above) | - |

## 📁 Output Structure

```
experiments/devign_vs_llm/
├── data/
│   ├── sample_data.csv           # 200 functions with code
│   ├── ground_truth.csv          # Labels for evaluation
│   └── code_snippets/            # Code files (for Devign)
├── results/
│   ├── devign/
│   │   └── predictions.csv       # Devign predictions
│   ├── llm_basic/
│   │   ├── predictions.csv       # LLM basic predictions
│   │   └── experiment.log        # Run log
│   └── llm_cot/
│       ├── predictions.csv       # LLM CoT predictions
│       ├── responses/            # Individual reasoning
│       └── experiment.log        # Run log
└── analysis/
    ├── metrics_comparison.csv    # Performance table
    ├── agreement_matrix.csv      # Method agreements
    └── cwe_breakdown.csv         # Per-CWE performance
```

## ⚙️ Requirements

- **GPU**: GTX 1070 or better (8GB+ VRAM)
- **RAM**: 16GB+
- **Ollama**: Installed with codellama:13b-instruct pulled
- **Time**: 4-7 hours for full experiment

## 🎯 Research Question

**Which approach is more effective for detecting vulnerabilities in pull requests: classical graph neural networks (Devign) or modern large language models (CodeLlama)?**

### Experimental Conditions

1. **Devign (Baseline)** - GNN using code property graphs
2. **LLM Basic** - Simple yes/no prompt
3. **LLM Chain-of-Thought** - Step-by-step reasoning

### Dataset

- **Source**: CVEFixes C/C++ methods
- **Size**: 200 functions (stratified random sample)
- **Balance**: 100 vulnerable, 100 non-vulnerable

## 📈 Expected Results

Based on similar research:

- **Devign**: 60-65% accuracy, good on complex bugs
- **LLM Basic**: 55-65% accuracy, fast but simple
- **LLM CoT**: 60-70% accuracy, better with reasoning

**Key finding**: Methods have complementary strengths - some samples caught by one but missed by others.

## 🔧 Troubleshooting

### Ollama not running
```bash
ollama serve
ollama pull codellama:13b-instruct
```

### Out of memory
```bash
# Use 7B model instead
python run_llm_basic.py --model ollama-codellama-7b
```

### Can't find dataset
Verify: `datasets/CVEFixes_v1.0.7/cvefixed_c_cpp_method.csv` exists

## 📖 More Information

- **Devign Paper**: [Devign: Effective Vulnerability Identification by Learning Comprehensive Program Semantics via Graph Neural Networks](https://arxiv.org/abs/1909.03496)
- **CodeLlama Paper**: [Code Llama: Open Foundation Models for Code](https://arxiv.org/abs/2308.12950)
- **CVEFixes Dataset**: [CVEfixes: Automated Collection of Vulnerabilities and Their Fixes](https://arxiv.org/abs/2110.08453)

## ✅ Status

**Ready to run!** All scripts tested and documented.

Start your experiment:
```bash
python experiments/devign_vs_llm/setup_experiment.py
```

---

**Questions?** See documentation or check experiment logs in `results/*/experiment.log`
