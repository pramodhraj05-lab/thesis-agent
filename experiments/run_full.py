"""The full experiment: 8 configurations (RAG x MCP x MULTI) x 30 tasks x N repeats.

Resumable: every answer is saved straight away to results/full/<config>_rep<N>.json.
If it stops (rate limit, no internet), run the same command again and it continues.

Examples:
  python -m experiments.run_full --reps 2                    # everything
  python -m experiments.run_full --reps 1 --tasks T01,T02    # quick smoke test
  python -m experiments.run_full --only rag1_mcp1_multi1     # one configuration
"""
import argparse, json, os, sys, time
from agents.model1_baseline import MODEL
from agents.pipeline import CONFIGS, config_name, run
from agents.scoring import score

p = argparse.ArgumentParser()
p.add_argument("--reps", type=int, default=2, help="how many times each configuration runs")
p.add_argument("--tasks", default="", help="comma-separated task ids (default: all 30)")
p.add_argument("--only", default="", help="comma-separated configuration names")
args = p.parse_args()

tasks = json.load(open("data/benchmark/tasks.json"))
if args.tasks:
    tasks = [t for t in tasks if t["id"] in args.tasks.split(",")]
configs = [c for c in CONFIGS if not args.only or config_name(*c) in args.only.split(",")]
os.makedirs("results/full", exist_ok=True)

total = args.reps * len(configs) * len(tasks)
done_now, started = 0, time.time()

for rep in range(1, args.reps + 1):                 # finish repeat 1 of everything before repeat 2
    for rag, mcp, multi in configs:
        name = config_name(rag, mcp, multi)
        path = f"results/full/{name}_rep{rep}.json"
        results = json.load(open(path)) if os.path.exists(path) else []
        done = {r["id"] for r in results}
        for task in tasks:
            if task["id"] in done:
                continue
            print(f"[{name} rep{rep}] {task['id']}...", flush=True)
            try:
                answer, stats, secs = run(task["scenario"], rag=rag, mcp=mcp, multi=multi)
            except Exception as e:
                print(f"\nStopped at {name} rep{rep} {task['id']}: {type(e).__name__}: {str(e)[:300]}")
                print("Progress is saved. Run the same command again to continue.")
                sys.exit(1)
            recall, precision = score(answer.articles, task["expected_articles"])
            f1 = 2 * recall * precision / (recall + precision) if recall + precision else 0.0
            results.append({
                "id": task["id"], "config": name, "rag": rag, "mcp": mcp, "multi": multi, "rep": rep,
                "model": MODEL, "ai_articles": answer.articles, "ai_requirements": answer.requirements,
                "recall": recall, "precision": precision, "f1": f1,
                "seconds": round(secs, 2), "calls": stats.calls, "tool_calls": stats.tool_calls,
                "tokens_in": stats.tokens_in, "tokens_out": stats.tokens_out, "trace": stats.trace,
            })
            json.dump(results, open(path, "w"), indent=2)   # save after every question
            done_now += 1
            print(f"   F1={f1:.2f}  recall={recall:.0%}  precision={precision:.0%}  "
                  f"{secs:.0f}s  {stats.tokens_in + stats.tokens_out} tokens  {stats.tool_calls} tool calls")
        if results:
            f1s = [r["f1"] for r in results]
            print(f"== {name} rep{rep}: {len(results)} tasks, mean F1 = {sum(f1s) / len(f1s):.2f}")

print(f"\nAll done. {done_now} new answers in {(time.time() - started) / 60:.0f} minutes.")
print("Next: python -m experiments.analyse")
