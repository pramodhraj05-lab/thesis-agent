"""Proof for one run, so a person can check the agent's work on the website.

1. tool_evidence:   for every MCP tool call in the trace, the text the MCP server sent back.
                    The server only reads the official law files, so we can rebuild the same text here.
2. article_sources: for every article in the answer, where it came from:
                    read with an MCP tool, given by RAG, or neither (the AI's own memory).
"""
import json
import re

from agents.laws import find_law, lookup, parse, titles

MAX_TEXT = 3000  # same limit as the MCP server's get_article


def tool_evidence(trace):
    """Turn trace lines like 'MCP: get_article({"ref": "GDPR Art. 32"})' into what the tool returned."""
    evidence = []
    for line in trace or []:
        match = re.match(r"^MCP: (\w+)\((.*)\)$", line, re.S)
        if not match:
            continue
        tool = match.group(1)
        try:
            arguments = json.loads(match.group(2) or "{}")
        except Exception:
            arguments = {}
        item = {"tool": tool, "args": arguments}

        if tool == "get_article":
            found = lookup(str(arguments.get("ref", "")))
            if found:
                item.update(ok=True, id=found["id"], title=found["title"], page=found["page"],
                            pdf=found["pdf"], eurlex=found["eurlex"], text=found["text"][:MAX_TEXT])
            else:
                item.update(ok=False, note=f"{arguments.get('ref')} does not exist in the official text")

        elif tool == "list_articles":
            law = find_law(str(arguments.get("law", "")))
            if law:
                all_titles = titles(law)
                lines = [f"{law} Art. {n}: {t}" for n, t in sorted(all_titles.items())]
                item.update(ok=True, note=f"{len(all_titles)} article titles of {law}", text="\n".join(lines))
            else:
                item.update(ok=False, note=f"Unknown law '{arguments.get('law')}'")

        else:
            item.update(ok=False, note="Not a tool on the MCP server, so the call was rejected")
        evidence.append(item)
    return evidence


def article_sources(articles, evidence, retrieved, rag):
    """For each article in the answer: does it exist, which tool call read it, which RAG place gave it."""
    read_by_tool = {}  # article -> number of the first tool call that read it
    for number, item in enumerate(evidence, start=1):
        if item["tool"] == "get_article" and item.get("ok"):
            read_by_tool.setdefault(parse(item["id"]), number)

    rag_place = {}  # article -> its place in the RAG list (1 = closest)
    if rag:
        for place, ref in enumerate(retrieved, start=1):
            rag_place[parse(ref)] = place

    rows = []
    for article in articles:
        key = parse(article)
        rows.append({
            "article": article,
            "exists": bool(key) and lookup(article) is not None,
            "read_mcp": key in read_by_tool,
            "mcp_call": read_by_tool.get(key),
            "in_rag": key in rag_place,
            "rag_rank": rag_place.get(key),
            "rag_total": len(retrieved) if rag else 0,
        })
    return rows
