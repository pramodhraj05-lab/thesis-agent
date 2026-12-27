from pypdf import PdfReader

from agents import prompts
from agents.ai import ask_web
from agents.laws import parse
from agents.rag import search_laws

PART_SIZE = 1200
MAX_PARTS = 8


def read_pdf(file):
    return "\n".join(page.extract_text() or "" for page in PdfReader(file).pages)


def split_text(text, size=PART_SIZE):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    parts = []
    current = ""
    for line in lines:
        while len(line) > size:
            parts.append(line[:size])
            line = line[size:]
        if current and len(current) + len(line) + 1 > size:
            parts.append(current)
            current = ""
        current += line + "\n"
    if current:
        parts.append(current)
    return parts


def same_text(text):
    return " ".join(text.lower().split())


def map_part(part):
    law_text, found = search_laws(part, k=4)
    answer, model = ask_web(prompts.DOCUMENT.format(chunk=part, law_text=law_text), "mappings")
    retrieved = {parse(f) for f in found}

    rows = []
    for m in answer["mappings"]:
        articles = m.get("articles", [])
        quote = m.get("quote", "")
        rows.append({
            "Requirement": m.get("requirement", ""),
            "Articles": ", ".join(articles),
            "Reason": m.get("reason", ""),
            "Quote": quote,
            "QuoteFound": bool(quote.strip()) and same_text(quote) in same_text(part),
            "Grounded": bool(articles) and all(parse(a) in retrieved for a in articles),
            "Retrieved": ", ".join(found),
        })
    return rows, model
