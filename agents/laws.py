"""The official law text. Reads the three PDFs in data/laws/ (downloaded from EUR-Lex) and finds
one article: its text and the page it starts on, so a person can check it at the source.
"""
import json
import os
import re

from pypdf import PdfReader

LAWS = {
    "GDPR": {"file": "gdpr", "title": "Regulation (EU) 2016/679 (GDPR)", "celex": "32016R0679"},
    "NIS2": {"file": "nis2", "title": "Directive (EU) 2022/2555 (NIS2)", "celex": "32022L2555"},
    "AI Act": {"file": "ai_act", "title": "Regulation (EU) 2024/1689 (AI Act)", "celex": "32024R1689"},
}

CACHE = "rag/law_articles.json"  # the PDFs are read once and saved here, so later starts are fast
loaded = {}                      # law name -> {article number: (page, text)}


def parse(ref):
    """'GDPR Art. 32', 'gdpr art 32' or 'AI Act Art.14' -> ('GDPR', 32). None if it is not one of the 3 laws."""
    match = re.match(r"\s*(gdpr|nis2|nis 2|ai act)\s*art(?:icle)?\.?\s*(\d+)", ref, re.I)
    if not match:
        return None
    names = {"gdpr": "GDPR", "nis2": "NIS2", "nis 2": "NIS2", "ai act": "AI Act"}
    return names[match.group(1).lower()], int(match.group(2))


def read_pdf(law):
    """Read one law PDF and split it into articles: {article number: (first page, text)}.

    Rules: stop at the annexes, and article numbers must go up one by one
    (1, 2, 3 ...). A line like "Article 5" that is out of order is just a mention
    inside another article, so we keep it as normal text.
    """
    reader = PdfReader(f"data/laws/{LAWS[law]['file']}.pdf")
    articles = {}   # number -> (page, list of text pieces)
    next_number = 1
    current = None  # the article we are inside right now

    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        annex = re.search(r"^ANNEX I\b", text, re.M)
        if annex:
            text = text[:annex.start()]

        position = 0
        for heading in re.finditer(r"^Article (\d+)\s*$", text, re.M):
            if current is not None:
                articles[current][1].append(text[position:heading.start()])
            number = int(heading.group(1))
            if number == next_number:          # a new article starts here
                articles[number] = (page_number, [])
                current = number
                next_number += 1
            elif current is not None:          # out of order: keep it as normal text
                articles[current][1].append(heading.group(0))
            position = heading.end()

        if current is not None:
            articles[current][1].append(text[position:])
        if annex:
            break

    return {number: (page, "".join(pieces).strip()) for number, (page, pieces) in articles.items()}


def load(law):
    """All articles of one law, from the cache file (or from the PDF the first time)."""
    if law in loaded:
        return loaded[law]
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    if law not in cache:
        cache[law] = {str(n): value for n, value in read_pdf(law).items()}
        json.dump(cache, open(CACHE, "w"))
    loaded[law] = {int(n): tuple(value) for n, value in cache[law].items()}
    return loaded[law]


def titles(law):
    """Article number -> title (the first line of the article), e.g. 32 -> 'Security of processing'."""
    return {n: text.split("\n", 1)[0].strip() for n, (page, text) in load(law).items()}


def find_law(name):
    """'gdpr' or ' GDPR ' -> 'GDPR'. None if it is not one of the 3 laws."""
    for law in LAWS:
        if law.lower() == name.strip().lower():
            return law
    return None


def lookup(ref):
    """Everything a reviewer needs for one article, or None if the article does not exist."""
    parsed = parse(ref)
    if not parsed:
        return None
    law, number = parsed
    found = load(law).get(number)
    if not found:
        return None
    page, text = found
    return {
        "id": f"{law} Art. {number}",
        "law": law,
        "article": number,
        "title": LAWS[law]["title"],
        "page": page,
        "text": text,
        "pdf": f"/api/law-pdf/{LAWS[law]['file']}#page={page}",
        "eurlex": f"https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:{LAWS[law]['celex']}",
    }
