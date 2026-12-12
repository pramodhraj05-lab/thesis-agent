"""Document mapper (website): read a PDF such as a hospital security policy, find the security
requirements in it, and map each one to GDPR, NIS2 or AI Act articles.

For each part of the document:
  1. RAG finds the 4 law articles closest in meaning to that part
  2. The AI lists the requirements, the exact sentence each one comes from, and the articles
  3. Our code checks the AI's work: is the quoted sentence really in the document,
     and were the articles really in the law text we gave it?
"""
from pypdf import PdfReader

from agents import prompts
from agents.ai import ask_web
from agents.laws import parse
from agents.rag import search_laws

PART_SIZE = 1200  # characters in each part of the document
MAX_PARTS = 8     # only the first 8 parts are mapped (keeps the cost low)


def read_pdf(file):
    """All the text in a PDF (a file path or an uploaded file)."""
    return "\n".join(page.extract_text() or "" for page in PdfReader(file).pages)


def split_text(text, size=PART_SIZE):
    """Cut the text into parts of at most `size` characters, at line breaks."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    parts = []
    current = ""
    for line in lines:
        while len(line) > size:  # one very long line is cut into pieces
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
    """Lower case and single spaces, so PDF line breaks do not matter when we compare text."""
    return " ".join(text.lower().split())


def map_part(part):
    """Map one part of the document. Returns (rows, the model that answered)."""
    law_text, found = search_laws(part, k=4)
    answer, model = ask_web(prompts.DOCUMENT.format(chunk=part, law_text=law_text), "mappings")
    retrieved = {parse(f) for f in found}  # "GDPR Art. 32(a)" counts as GDPR Art. 32

    rows = []
    for m in answer["mappings"]:
        articles = m.get("articles", [])
        quote = m.get("quote", "")
        rows.append({
            "Requirement": m.get("requirement", ""),
            "Articles": ", ".join(articles),
            "Reason": m.get("reason", ""),
            "Quote": quote,
            # the sentence the AI quoted really is in the document (it did not make it up)
            "QuoteFound": bool(quote.strip()) and same_text(quote) in same_text(part),
            # every article it gave was in the law text that RAG found
            "Grounded": bool(articles) and all(parse(a) in retrieved for a in articles),
            "Retrieved": ", ".join(found),
        })
    return rows, model
