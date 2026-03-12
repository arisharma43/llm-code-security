# Quick check if this is the issue:
import pandas as pd
cot = pd.read_csv('experiments/devign_vs_llm/results/llm_basic/predictions.csv')
pred_0 = (cot['prediction'] == 0).sum()
pred_1 = (cot['prediction'] == 1).sum()
print(f"Predicting safe: {pred_0} ({pred_0/len(cot)*100:.1f}%)")
print(f"Predicting vuln: {pred_1} ({pred_1/len(cot)*100:.1f}%)")# Quick check if this is the issue:
