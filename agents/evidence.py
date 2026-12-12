"""Evidence for one run, so a person can check the agent's work.

1. tool_evidence: for every MCP tool call in the trace, what the MCP server returned.
   The MCP server only reads the official law files (agents/law_lookup.py), so the same
   call gives the same text; it is re-created here from those files.
2. article_sources: for every article in the final answer, where it came from:
   read with an MCP tool, given by RAG, or neither (the model's own memory).
"""
import json, re
from agents.law_lookup import LAWS, lookup, parse, titles

CALL = re.compile(r"^MCP: (\w+)\((.*)\)$", re.S)
MAX_TEXT = 3000   # same limit as the MCP server's get_article

def tool_evidence(trace):
    out = []
    for line in trace or []:
        m = CALL.match(line)
        if not m:
            continue
        name, raw = m.group(1), m.group(2)
        try:
            args = json.loads(raw or "{}")
        except Exception:
            args = {}
        item = {"tool": name, "args": args}
        if name == "get_article":
            found = lookup(str(args.get("ref", "")))
            if found:
                item.update(ok=True, id=found["id"], title=found["title"], page=found["page"],
                            pdf=found["pdf"], eurlex=found["eurlex"], text=found["text"][:MAX_TEXT])
            else:
                item.update(ok=False, note=f"{args.get('ref')} does not exist in the official text")
        elif name == "list_articles":
            law = next((k for k in LAWS if k.lower() == str(args.get("law", "")).strip().lower()), None)
            if law:
                t = titles(law)
                item.update(ok=True, note=f"{len(t)} article titles of {law}",
                            text="\n".join(f"{law} Art. {n}: {x}" for n, x in sorted(t.items())))
            else:
                item.update(ok=False, note=f"Unknown law '{args.get('law')}'")
        else:
            item.update(ok=False, note="Not a tool on the MCP server, so the call was rejected")
        out.append(item)
    return out

def article_sources(articles, evidence, retrieved, rag):
    """For each answer article: does it exist, which MCP call read it (number), which RAG rank gave it."""
    reads = {}
    for i, e in enumerate(evidence, 1):
        if e["tool"] == "get_article" and e.get("ok"):
            reads.setdefault(parse(e["id"]), i)
    ranks = {parse(r): i for i, r in enumerate(retrieved, 1)} if rag else {}
    rows = []
    for a in articles:
        p = parse(a)
        rows.append({"article": a, "exists": bool(p) and lookup(a) is not None,
                     "read_mcp": p in reads, "mcp_call": reads.get(p),
                     "in_rag": p in ranks, "rag_rank": ranks.get(p), "rag_total": len(retrieved) if rag else 0})
    return rows
