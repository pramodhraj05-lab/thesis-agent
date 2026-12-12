"""Build the RAG database ONCE: put all 258 articles of the 3 laws into ChromaDB.

ChromaDB turns each article into an embedding (numbers that describe its meaning) using its
built-in model all-MiniLM-L6-v2. Later, search_laws() finds the articles closest to a question.

Run once:  python rag/build_index.py
(Already done for the thesis. Running it again rebuilds the same database.)
"""
import re

import chromadb
from pypdf import PdfReader

LAWS = {"gdpr": "GDPR", "nis2": "NIS2", "ai_act": "AI Act"}  # file name -> law name


def split_articles(text):
    """Split the full law text into {article number: article text}.
    Same rules as agents/laws.py: drop the annexes, and numbers must go up one by one."""
    text = re.split(r"^ANNEX I\b", text, maxsplit=1, flags=re.M)[0]
    pieces = re.split(r"^Article (\d+)\s*$", text, flags=re.M)  # [before, "1", text, "2", text, ...]
    articles = {}
    next_number = 1
    current = None
    for i in range(1, len(pieces), 2):
        number = int(pieces[i])
        body = pieces[i + 1]
        if number == next_number:      # a new article
            articles[number] = body.strip()
            current = number
            next_number += 1
        elif current is not None:      # out of order: just a mention, keep it as normal text
            articles[current] += f"\nArticle {number}\n{body}"
    return articles


def main():
    client = chromadb.PersistentClient(path="rag/chroma_db")
    try:
        client.delete_collection("laws")  # start fresh every time
    except Exception:
        pass
    collection = client.create_collection("laws")

    for file, law in LAWS.items():
        text = "\n".join(page.extract_text() for page in PdfReader(f"data/laws/{file}.pdf").pages)
        articles = split_articles(text)
        collection.add(
            ids=[f"{law} Art. {n}" for n in articles],
            documents=[f"{law} Article {n}\n{body}" for n, body in articles.items()],
            metadatas=[{"law": law, "article": n} for n in articles],
        )
        print(f"{law}: {len(articles)} articles stored")

    print("Total stored:", collection.count())
    test = collection.query(query_texts=["report a data breach within 72 hours"], n_results=3)
    print("Test search, top 3:", test["ids"][0])


if __name__ == "__main__":
    main()
