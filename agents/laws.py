import json
import os
import re

from pypdf import PdfReader

LAWS = {
    "GDPR": {"file": "gdpr", "title": "Regulation (EU) 2016/679 (GDPR)", "celex": "32016R0679"},
    "NIS2": {"file": "nis2", "title": "Directive (EU) 2022/2555 (NIS2)", "celex": "32022L2555"},
    "AI Act": {"file": "ai_act", "title": "Regulation (EU) 2024/1689 (AI Act)", "celex": "32024R1689"},
}

CACHE = "rag/law_articles.json"
loaded = {}


def parse(ref):
    match = re.match(r"\s*(gdpr|nis2|nis 2|ai act)\s*art(?:icle)?\.?\s*(\d+)", ref, re.I)
    if not match:
        return None
    names = {"gdpr": "GDPR", "nis2": "NIS2", "nis 2": "NIS2", "ai act": "AI Act"}
    return names[match.group(1).lower()], int(match.group(2))


def read_pdf(law):
    reader = PdfReader(f"data/laws/{LAWS[law]['file']}.pdf")
    articles = {}
    next_number = 1
    current = None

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
            if number == next_number:
                articles[number] = (page_number, [])
                current = number
                next_number += 1
            elif current is not None:
                articles[current][1].append(heading.group(0))
            position = heading.end()

        if current is not None:
            articles[current][1].append(text[position:])
        if annex:
            break

    return {number: (page, "".join(pieces).strip()) for number, (page, pieces) in articles.items()}


def load(law):
    if law in loaded:
        return loaded[law]
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    if law not in cache:
        cache[law] = {str(n): value for n, value in read_pdf(law).items()}
        json.dump(cache, open(CACHE, "w"))
    loaded[law] = {int(n): tuple(value) for n, value in cache[law].items()}
    return loaded[law]


def titles(law):
    return {n: text.split("\n", 1)[0].strip() for n, (page, text) in load(law).items()}


def find_law(name):
    for law in LAWS:
        if law.lower() == name.strip().lower():
            return law
    return None


def lookup(ref):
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
