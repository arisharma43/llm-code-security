"""
Create a 200-sample Juliet C++ test set in the same format as CVEFixes sample_data.csv.

Juliet is a synthetic vulnerability benchmark from NIST with clear-cut
vulnerable/safe function pairs. It provides an upper-bound estimate: if models
fail on Juliet, they are not fit for the task; if they pass, CVEFixes is the
harder real-world challenge.

The Juliet archive (cpp-1.3.tar.gz) is read directly without full extraction.
Samples are drawn from the top-2 CWEs by frequency: CWE-787 and CWE-125.

Output: experiments/devign_vs_llm/data/juliet_sample_200.csv
  (same schema as sample_data.csv: Unnamed: 0, code, vul, cwe_id)

Then run with:
    python experiments/devign_vs_llm/run_llm_basic.py \\
        --data experiments/devign_vs_llm/data/juliet_sample_200.csv \\
        --output experiments/devign_vs_llm/results/llm_basic_fewshot_juliet \\
        --prompt_type basic_fewshot
"""
import io
import os
import sys
import tarfile
import random
import pandas as pd
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent.parent))

ARCHIVE = "datasets/juliet/cpp-1.3.tar.gz"
CSV     = "datasets/juliet/juliet-cpp-1.3.csv"
OUTPUT  = "experiments/devign_vs_llm/data/juliet_sample_200.csv"

# CWE-122: Heap-Based Buffer Overflow (closest to CVEFixes CWE-787)
# CWE-121: Stack-Based Buffer Overflow (also related to CWE-787)
# Both are clearly-defined memory safety bugs with simple vulnerable/safe patterns.
TARGET_CWES  = ["CWE122", "CWE121"]
SAMPLES_EACH = 50   # 50 vuln + 50 safe per CWE = 200 total
SEED         = 42

# Mapping from Juliet CWE name → CVEFixes CWE ID format
CWE_MAP = {
    "CWE122": "CWE-122 (Heap-BoF)",
    "CWE121": "CWE-121 (Stack-BoF)",
}


def read_file_from_archive(tar, member_name):
    """Read a single file from the open tarfile."""
    try:
        f = tar.extractfile(member_name)
        if f is None:
            return None
        return f.read().decode("utf-8", errors="replace")
    except Exception:
        return None


def main():
    random.seed(SEED)

    print(f"Loading Juliet CSV: {CSV}")
    df = pd.read_csv(CSV)
    print(f"Total rows: {len(df)}")
    print(f"CWE distribution (top 5): {df['cwe'].value_counts().head(5).to_dict()}")

    # Filter to target CWEs and build archive path map
    df_filtered = df[df["cwe"].isin(TARGET_CWES)].copy()
    print(f"\nRows in target CWEs: {len(df_filtered)}")

    # The archive contains cpp-1.3/<csv_path>
    # CSV paths are like: C/testcases/CWE787_.../foo.c
    # Archive member paths: cpp-1.3/C/testcases/CWE787_.../foo.c
    df_filtered["archive_path"] = "cpp-1.3/" + df_filtered["file"].str.strip("/")

    # Sample balanced sets per CWE
    samples = []
    print(f"\nOpening archive: {ARCHIVE} (this may take 30s)...")

    with tarfile.open(ARCHIVE, "r:gz") as tar:
        # Build a name→member index for fast lookup
        print("Building member index...")
        member_names = set(tar.getnames())
        print(f"Total archive members: {len(member_names)}")

        for cwe in TARGET_CWES:
            cwe_df = df_filtered[df_filtered["cwe"] == cwe]
            vuln_df = cwe_df[cwe_df["vul"] == 1]
            safe_df = cwe_df[cwe_df["vul"] == 0]

            n = min(SAMPLES_EACH, len(vuln_df), len(safe_df))
            vuln_sample = vuln_df.sample(n=n, random_state=SEED)
            safe_sample  = safe_df.sample(n=n, random_state=SEED)

            print(f"\nCWE {cwe}: {n} vulnerable + {n} safe selected")

            for _, row in pd.concat([vuln_sample, safe_sample]).iterrows():
                apath = row["archive_path"]
                if apath not in member_names:
                    print(f"  SKIP (not in archive): {apath}")
                    continue
                code = read_file_from_archive(tar, apath)
                if code is None or len(code.strip()) < 20:
                    print(f"  SKIP (empty/unreadable): {apath}")
                    continue
                samples.append({
                    "Unnamed: 0": len(samples),
                    "code":       code,
                    "vul":        bool(row["vul"]),
                    "cwe_id":     CWE_MAP.get(cwe, cwe),
                })

    print(f"\nSuccessfully read {len(samples)} code samples")

    # Shuffle and truncate to 200
    random.shuffle(samples)
    samples = samples[:200]

    df_out = pd.DataFrame(samples)
    df_out.reset_index(drop=True, inplace=True)
    df_out["Unnamed: 0"] = range(len(df_out))

    if len(df_out) == 0:
        print("ERROR: No samples collected. Check archive paths and CWE names.")
        return

    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    df_out.to_csv(OUTPUT, index=False)
    print(f"\nSaved {len(df_out)} samples to: {OUTPUT}")
    vuln_count = int(df_out["vul"].astype(int).sum())
    print(f"Vulnerable: {vuln_count}  Safe: {len(df_out) - vuln_count}")
    print(f"CWE breakdown: {df_out['cwe_id'].value_counts().to_dict()}")
    print("\nNext steps:")
    print(f"  python experiments/devign_vs_llm/run_llm_basic.py \\")
    print(f"      --data {OUTPUT} \\")
    print(f"      --output experiments/devign_vs_llm/results/llm_basic_fewshot_juliet \\")
    print(f"      --prompt_type basic_fewshot --max_samples 20  # validate first")


if __name__ == "__main__":
    main()
