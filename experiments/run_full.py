"""The full experiment: 8 configurations x 30 scenarios.

Every answer is saved straight away in results/full/<config>_rep<N>.json.
If the run stops (rate limit, no internet), run the same command again and it carries on.

Run everything once:   python -m experiments.run_full
Quick test, 2 tasks:   python -m experiments.run_full --tasks T01,T02
Run it twice:          python -m experiments.run_full --reps 2
"""
import argparse
import json
import os
import sys
import time

from agents.ai import MODEL
from agents.pipeline import CONFIGS, config_name, run
from agents.scoring import f1, score

parser = argparse.ArgumentParser()
parser.add_argument("--reps", type=int, default=1, help="how many times each configuration runs")
parser.add_argument("--tasks", default="", help="task ids, for example T01,T02 (default: all 30)")
args = parser.parse_args()

tasks = json.load(open("data/benchmark/tasks.json"))
if args.tasks:
    tasks = [t for t in tasks if t["id"] in args.tasks.split(",")]
os.makedirs("results/full", exist_ok=True)
started = time.time()


def run_one(task, rag, mcp, multi, rep):
    """Run one scenario in one configuration and return the result row that we save."""
    answer, usage, seconds = run(task["scenario"], rag=rag, mcp=mcp, multi=multi)
    recall, precision = score(answer["articles"], task["expected_articles"])
    return {
        "id": task["id"], "config": config_name(rag, mcp, multi), "rag": rag, "mcp": mcp, "multi": multi, "rep": rep,
        "model": MODEL, "ai_articles": answer["articles"], "ai_requirements": answer["requirements"],
        "recall": recall, "precision": precision, "f1": f1(recall, precision),
        "seconds": round(seconds, 2), "calls": usage.calls, "tool_calls": usage.tool_calls,
        "tokens_in": usage.tokens_in, "tokens_out": usage.tokens_out, "trace": usage.trace,
    }


for rep in range(1, args.reps + 1):
    for rag, mcp, multi in CONFIGS:
        name = config_name(rag, mcp, multi)
        path = f"results/full/{name}_rep{rep}.json"
        results = json.load(open(path)) if os.path.exists(path) else []
        already_done = {r["id"] for r in results}

        for task in tasks:
            if task["id"] in already_done:
                continue
            print(f"[{name} rep{rep}] {task['id']}...", flush=True)
            try:
                row = run_one(task, rag, mcp, multi, rep)
            except Exception as error:
                print(f"\nStopped at {name} {task['id']}: {type(error).__name__}: {str(error)[:300]}")
                print("Progress is saved. Run the same command again to carry on.")
                sys.exit(1)
            results.append(row)
            json.dump(results, open(path, "w"), indent=2)  # save after every answer
            print(f"   F1={row['f1']:.2f}  recall={row['recall']:.0%}  precision={row['precision']:.0%}  "
                  f"{row['seconds']:.0f}s  {row['tokens_in'] + row['tokens_out']} tokens  {row['tool_calls']} tool calls")

        if results:
            mean_f1 = sum(r["f1"] for r in results) / len(results)
            print(f"== {name} rep{rep}: {len(results)} tasks, mean F1 = {mean_f1:.2f}")

print(f"\nAll done in {(time.time() - started) / 60:.0f} minutes. Next: python -m experiments.analyse")
