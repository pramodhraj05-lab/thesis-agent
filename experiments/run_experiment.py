import json, os, sys
from agents.model1_baseline import ask

use_rag = "--rag" in sys.argv
rep = int(sys.argv[sys.argv.index("--rep") + 1]) if "--rep" in sys.argv else 1
name = f"rag-{'on' if use_rag else 'off'}" + (f"_rep{rep}" if rep > 1 else "")
path = f"results/{name}.json"

def score(ai_articles, correct_articles):
    ai = {a.strip().lower() for a in ai_articles}
    correct = {c.strip().lower() for c in correct_articles}
    hits = len(ai & correct)
    recall = hits / len(correct)
    precision = hits / len(ai) if ai else 0.0
    return recall, precision

tasks = json.load(open("data/benchmark/tasks.json"))
results = json.load(open(path)) if os.path.exists(path) else []
done = {r["id"] for r in results}
if done:
    print(f"Resuming {name}: {len(done)} of {len(tasks)} already done")

for task in tasks:
    if task["id"] in done:
        continue
    print(f"Asking {task['id']} ({name})...")
    try:
        answer = ask(task["scenario"], use_rag=use_rag)
    except Exception as e:
        print(f"\nStopped at {task['id']}: {e}")
        print(f"Progress is saved ({len(results)} of {len(tasks)}). Run the same command again to continue.")
        sys.exit(1)
    recall, precision = score(answer.articles, task["expected_articles"])
    print(f"  AI said: {answer.articles}")
    print(f"  recall={recall:.0%}  precision={precision:.0%}")
    results.append({
        "id": task["id"],
        "ai_articles": answer.articles,
        "ai_requirements": answer.requirements,
        "recall": recall,
        "precision": precision,
    })
    json.dump(results, open(path, "w"), indent=2)   # save after every question

avg_recall = sum(r["recall"] for r in results) / len(results)
avg_precision = sum(r["precision"] for r in results) / len(results)
print(f"\n{name} complete ({len(results)} questions): recall={avg_recall:.0%}  precision={avg_precision:.0%}")
