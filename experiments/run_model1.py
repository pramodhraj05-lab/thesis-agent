import json, sys
from agents.model1_baseline import ask

use_rag = "--rag" in sys.argv
name = "rag-on" if use_rag else "rag-off"

def score(ai_articles, correct_articles):
    ai = {a.strip().lower() for a in ai_articles}
    correct = {c.strip().lower() for c in correct_articles}
    hits = len(ai & correct)
    recall = hits / len(correct)
    precision = hits / len(ai) if ai else 0.0
    return recall, precision

tasks = json.load(open("data/benchmark/tasks.json"))
results = []
for task in tasks:
    print(f"Asking {task['id']} (RAG {'on' if use_rag else 'off'})...")
    answer = ask(task["scenario"], use_rag=use_rag)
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

avg_recall = sum(r["recall"] for r in results) / len(results)
avg_precision = sum(r["precision"] for r in results) / len(results)
print(f"\n{name} average: recall={avg_recall:.0%}  precision={avg_precision:.0%}")

json.dump(results, open(f"results/{name}.json", "w"), indent=2)
print(f"Saved to results/{name}.json")