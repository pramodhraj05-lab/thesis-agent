"""The statistics for the experiment (RQ1).

Reads every answer in results/full/ and writes to results/analysis/:
  summary.csv       mean recall, precision, F1, time and tokens for each of the 8 configurations
  anova.csv         the ANOVA test: does RAG, MCP or MULTI (or a mix of them) really change F1?
  main_effects.png  mean F1 with each switch off and on
  report.txt        the same results in plain sentences

ANOVA model:  F1 ~ RAG * MCP * MULTI + task
"+ task" takes out the fact that some of the 30 scenarios are simply harder than others.

Run:  python -m experiments.analyse
"""
import glob
import json
import os

import matplotlib
import pandas as pd
import statsmodels.formula.api as smf
from statsmodels.stats.anova import anova_lm

matplotlib.use("Agg")  # draw charts to a file, no window
import matplotlib.pyplot as plt  # noqa: E402

OUT = "results/analysis"
os.makedirs(OUT, exist_ok=True)

# 1. Load every saved answer into one table
rows = []
for path in sorted(glob.glob("results/full/*.json")):
    rows += json.load(open(path))
if not rows:
    raise SystemExit("No results yet. Run: python -m experiments.run_full")
df = pd.DataFrame(rows)
df["tokens"] = df["tokens_in"] + df["tokens_out"]

# 2. Mean results for each configuration
summary = (df.groupby(["config", "rag", "mcp", "multi"])
           .agg(runs=("f1", "size"), recall=("recall", "mean"), precision=("precision", "mean"),
                f1=("f1", "mean"), f1_sd=("f1", "std"), seconds=("seconds", "mean"),
                tokens=("tokens", "mean"), tool_calls=("tool_calls", "mean"))
           .reset_index()
           .sort_values("f1", ascending=False))
summary.to_csv(f"{OUT}/summary.csv", index=False)
lines = ["SUMMARY (mean per configuration, best first)", summary.round(3).to_string(index=False), ""]

# 3. ANOVA (only when all 8 configurations have results)
if df["config"].nunique() == 8:
    model = smf.ols("f1 ~ C(rag) * C(mcp) * C(multi) + C(id)", data=df).fit()
    table = anova_lm(model, typ=2)
    # partial eta squared = how big the effect is (0.01 small, 0.06 medium, 0.14 large)
    leftover = table.loc["Residual", "sum_sq"]
    table["partial_eta_sq"] = table["sum_sq"] / (table["sum_sq"] + leftover)
    table.loc["Residual", "partial_eta_sq"] = float("nan")
    table.to_csv(f"{OUT}/anova.csv")
    lines += ["3-WAY ANOVA ON F1 (task as block)", table.round(4).to_string(), ""]

    names = {"C(rag)": "RAG", "C(mcp)": "MCP", "C(multi)": "Multi-agent",
             "C(rag):C(mcp)": "RAG x MCP", "C(rag):C(multi)": "RAG x Multi-agent",
             "C(mcp):C(multi)": "MCP x Multi-agent", "C(rag):C(mcp):C(multi)": "RAG x MCP x Multi-agent"}
    lines.append("IN PLAIN WORDS (significant if p < 0.05)")
    for term, label in names.items():
        p = table.loc[term, "PR(>F)"]
        eta = table.loc[term, "partial_eta_sq"]
        verdict = "SIGNIFICANT" if p < 0.05 else "not significant"
        lines.append(f"  {label:<26} p = {p:.4f}  partial eta^2 = {eta:.3f}  -> {verdict}")
    lines.append("")
else:
    lines.append(f"ANOVA skipped: only {df['config'].nunique()} of 8 configurations have results.\n")

# 4. Main effect of each switch: mean F1 when it is off and when it is on
effects = []
for switch, label in [("rag", "RAG"), ("mcp", "MCP"), ("multi", "Multi-agent")]:
    off = df[df[switch] == 0]["f1"].mean()
    on = df[df[switch] == 1]["f1"].mean()
    effects.append((label, off, on))
    lines.append(f"{label:<12} off F1 = {off:.3f}   on F1 = {on:.3f}   change = {on - off:+.3f}")

report = "\n".join(lines)
open(f"{OUT}/report.txt", "w").write(report)
print(report)

# 5. Chart of the main effects
labels = [e[0] for e in effects]
x = range(len(effects))
fig, ax = plt.subplots(figsize=(7, 4))
ax.bar([i - 0.2 for i in x], [e[1] for e in effects], 0.4, label="off", color="#94a3b8")
ax.bar([i + 0.2 for i in x], [e[2] for e in effects], 0.4, label="on", color="#0891b2")
ax.set_xticks(list(x), labels)
ax.set_ylabel("Mean F1")
ax.set_ylim(0, 1)
ax.legend()
ax.set_title("Main effect of each switch on F1")
fig.tight_layout()
fig.savefig(f"{OUT}/main_effects.png", dpi=200)
print(f"\nSaved {OUT}/main_effects.png")
