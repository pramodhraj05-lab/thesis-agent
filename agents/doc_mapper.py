"""Document mapper: read a PDF (e.g. a hospital security policy), pull out the
security requirements in it, and map each one to GDPR / NIS2 / AI Act articles.

Flow for each part of the document:
  1. RAG finds the law articles closest in meaning to that part
  2. The AI model lists the requirements in it and the articles behind them
  3. Code checks which articles were really in the retrieved law text (grounding)
"""
from pypdf import PdfReader
from pydantic import BaseModel
from agents.model1_baseline import search_laws
from agents.web_ai import send_web
from agents.law_lookup import parse

CHUNK_CHARS = 1200   # size of each document part (small = more focused law search)
MAX_CHUNKS = 8       # free API limit: only the first 8 parts are mapped

class Mapping(BaseModel):
    requirement: str
    quote: str = ""
    articles: list[str]
    reason: str

class DocAnswer(BaseModel):
    mappings: list[Mapping]

PROMPT = """You are a security compliance assistant for a hospital.
Below is part of an organisation's document. Find every security requirement it states or implies.
For each requirement, copy the exact sentence from the document that states it (word for word, as "quote"),
list the EU law articles that directly require it, from GDPR, NIS2 and the EU AI Act,
and give a one-sentence reason. Only list articles whose text directly requires the measure.
Write each article in this exact format: "GDPR Art. <number>", "NIS2 Art. <number>", "AI Act Art. <number>".
If the text contains no security requirement, return an empty list.

Document text:
{chunk}

Relevant law text:
{law_text}

Reply with JSON only, in exactly this shape:
{{"mappings": [{{"requirement": "...", "quote": "...", "articles": ["..."], "reason": "..."}}]}}"""

def read_pdf(file):
    """Return all the text in a PDF (a path or an uploaded file)."""
    return "\n".join(page.extract_text() or "" for page in PdfReader(file).pages)

def split_text(text, size=CHUNK_CHARS):
    """Cut the text into parts of at most `size` characters, at line breaks
    (PDF text often has no blank lines, so lines are the safest place to cut)."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    chunks, current = [], ""
    for line in lines:
        while len(line) > size:              # a single huge line is cut into pieces
            chunks.append(line[:size]); line = line[size:]
        if current and len(current) + len(line) + 1 > size:
            chunks.append(current)
            current = ""
        current += line + "\n"
    if current:
        chunks.append(current)
    return chunks

def squash(text):
    """Lower-case and single spaces, so line breaks from the PDF do not matter when comparing."""
    return " ".join(text.lower().split())

def map_chunk(chunk):
    """Map one document part. Returns (rows, model that answered)."""
    law_text, found = search_laws(chunk, k=4)
    answer, model = send_web(PROMPT.format(chunk=chunk, law_text=law_text), DocAnswer)
    # compare at article level: "GDPR Art. 32(a)" counts as GDPR Art. 32
    retrieved = {parse(f) for f in found}
    rows = []
    for m in answer.mappings:
        rows.append({
            "Requirement": m.requirement,
            "Articles": ", ".join(m.articles),
            "Reason": m.reason,
            "Quote": m.quote,
            # quote found = the sentence the AI quoted really is in the document (it did not invent it)
            "QuoteFound": bool(m.quote.strip()) and squash(m.quote) in squash(chunk),
            # grounded = every article it gave was in the law text RAG retrieved
            "Grounded": bool(m.articles) and all(parse(a) in retrieved for a in m.articles),
            "Retrieved": ", ".join(found),
        })
    return rows, model

def map_document(text, progress=None):
    """Map the whole document. `progress(i, n)` is called after each part."""
    chunks = split_text(text)[:MAX_CHUNKS]
    rows = []
    for i, chunk in enumerate(chunks, 1):
        rows += map_chunk(chunk)[0]
        if progress:
            progress(i, len(chunks))
    return rows, len(chunks)
