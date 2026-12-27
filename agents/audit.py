import json, os
from datetime import datetime, timezone

PATH = "audit/audit_log.jsonl"

def log_event(user, action, details):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    event = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "user": user, "action": action, **details}
    with open(PATH, "a") as f:
        f.write(json.dumps(event) + "\n")

def read_events():
    if not os.path.exists(PATH):
        return []
    with open(PATH) as f:
        return [json.loads(line) for line in f if line.strip()]
