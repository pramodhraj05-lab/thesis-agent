"""Statistics for the full experiment (RQ1).

Reads results/full/*.json and writes to results/analysis/:
  summary.csv      mean recall, precision, F1, time and tokens for each of the 8 configurations
  anova.csv        3-way ANOVA on F1: does RAG / MCP / MULTI (or a combination) change the score?
  main_effects.png F1 with each switch off vs on
  report.txt       the same, in plain sentences

Model: F1 ~ RAG * MCP * MULTI + task
("+ task" removes the difference in difficulty between the 30 tasks, so the test is fairer.)

Run: python -m experiments.analyse
"""
import glob, json, os
import pandas as pd
import statsmodels.formula.api as smf
from statsmodels.stats.anova import anova_lm

OUT = "results/analysis"
os.makedirs(OUT, exist_ok=True)

rows = [r for path in sorted(glob.glob("results/full/*.json")) for r in json.load(open(path))]
if not rows:
    raise SystemExit("No results in results/full yet. Run: python -m experiments.run_full")
df = pd.DataFrame(rows)
df["tokens"] = df["tokens_in"] + df["tokens_out"]

# 1. Summary per configuration
summary = (df.groupby(["config", "rag", "mcp", "multi"])
             .agg(runs=("f1", "size"), recall=("recall", "mean"), precision=("precision", "mean"),
                  f1=("f1", "mean"), f1_sd=("f1", "std"), seconds=("seconds", "mean"),
                  tokens=("tokens", "mean"), tool_calls=("tool_calls", "mean"))
             .reset_index().sort_values("f1", ascending=False))
summary.to_csv(f"{OUT}/summary.csv", index=False)

lines = ["SUMMARY (mean per configuration, best first)", summary.round(3).to_string(index=False), ""]

# 2. ANOVA (needs all 8 configurations)
if df["config"].nunique() == 8:
    model = smf.ols("f1 ~ C(rag) * C(mcp) * C(multi) + C(id)", data=df).fit()
    table = anova_lm(model, typ=2)
    resid = table.loc["Residual", "sum_sq"]
    table["partial_eta_sq"] = table["sum_sq"] / (table["sum_sq"] + resid)
    table.loc["Residual", "partial_eta_sq"] = float("nan")
    table.to_csv(f"{OUT}/anova.csv")
    lines += ["3-WAY ANOVA ON F1 (task as block)", table.round(4).to_string(), ""]
    names = {"C(rag)": "RAG", "C(mcp)": "MCP", "C(multi)": "Multi-agent",
             "C(rag):C(mcp)": "RAG x MCP", "C(rag):C(multi)": "RAG x Multi-agent",
             "C(mcp):C(multi)": "MCP x Multi-agent", "C(rag):C(mcp):C(multi)": "RAG x MCP x Multi-agent"}
    lines.append("IN PLAIN WORDS (significant if p < 0.05)")
    for term, label in names.items():
        p, eta = table.loc[term, "PR(>F)"], table.loc[term, "partial_eta_sq"]
        verdict = "SIGNIFICANT" if p < 0.05 else "not significant"
        lines.append(f"  {label:<26} p = {p:.4f}  partial eta^2 = {eta:.3f}  -> {verdict}")
    lines.append("")
else:
    lines.append(f"ANOVA skipped: {df['config'].nunique()} of 8 configurations have results so far.\n")

# 3. Main effect of each switch: mean F1 off vs on
effects = []
for switch, label in [("rag", "RAG"), ("mcp", "MCP"), ("multi", "Multi-agent")]:
    m = df.groupby(switch)["f1"].mean()
    if len(m) == 2:
        effects.append((label, m.get(0), m.get(1)))
        lines.append(f"{label:<12} off F1 = {m.get(0):.3f}   on F1 = {m.get(1):.3f}   change = {m.get(1) - m.get(0):+.3f}")

report = "\n".join(lines)
open(f"{OUT}/report.txt", "w").write(report)
print(report)

# 4. Chart
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    if effects:
        fig, ax = plt.subplots(figsize=(7, 4))
        x = range(len(effects))
        ax.bar([i - 0.2 for i in x], [e[1] for e in effects], 0.4, label="off", color="#94a3b8")
        ax.bar([i + 0.2 for i in x], [e[2] for e in effects], 0.4, label="on", color="#0891b2")
        ax.set_xticks(list(x), [e[0] for e in effects])
        ax.set_ylabel("Mean F1"); ax.set_ylim(0, 1); ax.legend(); ax.set_title("Main effect of each switch on F1")
        fig.tight_layout(); fig.savefig(f"{OUT}/main_effects.png", dpi=200)
        print(f"\nSaved {OUT}/main_effects.png")
except ImportError:
    print("(matplotlib not installed: chart skipped)")
