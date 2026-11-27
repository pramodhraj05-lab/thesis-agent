import glob, json
from agents.scoring import score

tasks = {t["id"]: t for t in json.load(open("data/benchmark/tasks.json"))}
for path in sorted(glob.glob("results/*.json")):
    data = json.load(open(path))
    for r in data:
        r["recall"], r["precision"] = score(r["ai_articles"], tasks[r["id"]]["expected_articles"])
    json.dump(data, open(path, "w"), indent=2)
    rec = sum(r["recall"] for r in data) / len(data)
    pre = sum(r["precision"] for r in data) / len(data)
    print(f"{path}: {len(data)} questions, recall={rec:.0%} precision={pre:.0%}")
