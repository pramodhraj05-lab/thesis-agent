"""Look up one article in the OFFICIAL law PDFs (data/laws/, downloaded from EUR-Lex):
its full text and the page it starts on, so a human reviewer can check it at the source."""
import json, os, re
from functools import lru_cache
from pypdf import PdfReader

LAWS = {
    "GDPR": {"file": "gdpr", "title": "Regulation (EU) 2016/679 (GDPR)", "celex": "32016R0679"},
    "NIS2": {"file": "nis2", "title": "Directive (EU) 2022/2555 (NIS2)", "celex": "32022L2555"},
    "AI Act": {"file": "ai_act", "title": "Regulation (EU) 2024/1689 (AI Act)", "celex": "32024R1689"},
}
HEADING = re.compile(r"^Article (\d+)\s*$", re.M)

def parse(ref):
    """'GDPR Art. 32', 'gdpr art 32', 'AI Act Art.14' -> ('GDPR', 32). None if not one of the 3 laws."""
    m = re.match(r"\s*(gdpr|nis2|nis 2|ai act)\s*art(?:icle)?\.?\s*(\d+)", ref, re.I)
    if not m:
        return None
    law = {"gdpr": "GDPR", "nis2": "NIS2", "nis 2": "NIS2", "ai act": "AI Act"}[m.group(1).lower()]
    return law, int(m.group(2))

CACHE = "rag/law_articles.json"   # made once from the PDFs, so later starts are instant

@lru_cache(maxsize=None)
def load(law):
    """{article number: (first page, text)} for one law, from the cache file or the PDF."""
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    if law not in cache:
        cache[law] = {str(n): v for n, v in read_pdf(law).items()}
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        json.dump(cache, open(CACHE, "w"))
    return {int(n): tuple(v) for n, v in cache[law].items()}

def titles(law):
    """Article number -> title (the first line of the article), e.g. 32 -> 'Security of processing'."""
    return {n: text.split("\n", 1)[0].strip() for n, (_, text) in load(law).items()}

def read_pdf(law):
    """Read one law PDF: {article number: (first page, text)}.
    Same rule as rag/build_index.py: annexes dropped, article numbers must go up one by one."""
    pages = [p.extract_text() or "" for p in PdfReader(f"data/laws/{LAWS[law]['file']}.pdf").pages]
    articles, expected, current = {}, 1, None
    for page_no, text in enumerate(pages, 1):
        annex = re.search(r"^ANNEX I\b", text, re.M)
        if annex:
            text = text[:annex.start()]
        pos = 0
        for m in HEADING.finditer(text):
            if current is not None:
                articles[current][1].append(text[pos:m.start()])
            num = int(m.group(1))
            if num == expected:                    # the next real article starts here
                articles[num] = (page_no, [])
                current, expected = num, expected + 1
            elif current is not None:              # out-of-order "heading": keep as normal text
                articles[current][1].append(m.group(0))
            pos = m.end()
        if current is not None:
            articles[current][1].append(text[pos:])
        if annex:
            break
    return {n: (page, "".join(parts).strip()) for n, (page, parts) in articles.items()}

def lookup(ref):
    """Everything the reviewer needs for one cited article, or None if it does not exist."""
    parsed = parse(ref)
    if not parsed:
        return None
    law, num = parsed
    found = load(law).get(num)
    if not found:
        return None
    page, text = found
    return {"id": f"{law} Art. {num}", "law": law, "article": num, "title": LAWS[law]["title"],
            "page": page, "text": text,
            "pdf": f"/api/law-pdf/{LAWS[law]['file']}#page={page}",
            "eurlex": f"https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:{LAWS[law]['celex']}"}
