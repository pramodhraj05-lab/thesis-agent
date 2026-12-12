"""RAG (retrieval): find the law articles that are closest in meaning to a piece of text.

All 258 articles of GDPR, NIS2 and the AI Act are stored in a small database called ChromaDB
(folder rag/chroma_db, made once by rag/build_index.py). Each article is stored with an
"embedding": a list of numbers that describes its meaning. Texts with a similar meaning get
similar numbers, so ChromaDB can find the closest articles to any question.
"""
import chromadb

MAX_CHARS = 1500  # we only send the first 1,500 characters of each article, to keep the prompt small

laws = None  # the ChromaDB collection, opened the first time we need it


def search_laws(text, k=5):
    """Return the k closest articles: (their text joined together, their ids like 'GDPR Art. 33')."""
    global laws
    if laws is None:
        laws = chromadb.PersistentClient(path="rag/chroma_db").get_collection("laws")

    result = laws.query(query_texts=[text], n_results=k)
    ids = result["ids"][0]
    texts = [article[:MAX_CHARS] for article in result["documents"][0]]
    return "\n\n---\n\n".join(texts), ids
