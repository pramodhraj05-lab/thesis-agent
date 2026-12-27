import json
import re

from agents.laws import find_law, lookup, parse, titles

MAX_TEXT = 3000


def tool_evidence(trace):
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
    read_by_tool = {}
    for number, item in enumerate(evidence, start=1):
        if item["tool"] == "get_article" and item.get("ok"):
            read_by_tool.setdefault(parse(item["id"]), number)

    rag_place = {}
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
