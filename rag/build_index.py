import re

import chromadb
from pypdf import PdfReader

LAWS = {"gdpr": "GDPR", "nis2": "NIS2", "ai_act": "AI Act"}


def split_articles(text):
    text = re.split(r"^ANNEX I\b", text, maxsplit=1, flags=re.M)[0]
    pieces = re.split(r"^Article (\d+)\s*$", text, flags=re.M)
    articles = {}
    next_number = 1
    current = None
    for i in range(1, len(pieces), 2):
        number = int(pieces[i])
        body = pieces[i + 1]
        if number == next_number:
            articles[number] = body.strip()
            current = number
            next_number += 1
        elif current is not None:
            articles[current] += f"\nArticle {number}\n{body}"
    return articles


def main():
    client = chromadb.PersistentClient(path="rag/chroma_db")
    try:
        client.delete_collection("laws")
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
