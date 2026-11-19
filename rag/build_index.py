import re
import chromadb
from pypdf import PdfReader

LAWS = {"gdpr": "GDPR", "nis2": "NIS2", "ai_act": "AI Act"}

def split_articles(text):
    text = re.split(r"^ANNEX I\b", text, maxsplit=1, flags=re.M)[0]   # drop the annexes
    parts = re.split(r"^Article (\d+)\s*$", text, flags=re.M)
    articles, expected, current = {}, 1, None
    for i in range(1, len(parts), 2):
        num, body = int(parts[i]), parts[i + 1]
        if num == expected:                      # the next real article
            articles[num] = body.strip()
            current, expected = num, expected + 1
        elif current is not None:                # out-of-order "heading": keep it as normal text
            articles[current] += f"\nArticle {num}\n{body}"
    return articles

client = chromadb.PersistentClient(path="rag/chroma_db")
try:
    client.delete_collection("laws")             # start fresh every time
except Exception:
    pass
collection = client.create_collection("laws")

for file, label in LAWS.items():
    text = "\n".join(page.extract_text() for page in PdfReader(f"data/laws/{file}.pdf").pages)
    articles = split_articles(text)
    collection.add(
        ids=[f"{label} Art. {n}" for n in articles],
        documents=[f"{label} Article {n}\n{body}" for n, body in articles.items()],
        metadatas=[{"law": label, "article": n} for n in articles],
    )
    print(f"{label}: {len(articles)} articles stored")

print("Total stored:", collection.count())

test = collection.query(query_texts=["report a data breach within 72 hours"], n_results=3)
print("Test search, top 3:", test["ids"][0])