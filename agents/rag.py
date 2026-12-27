import chromadb

MAX_CHARS = 1500

laws = None


def search_laws(text, k=5):
    global laws
    if laws is None:
        laws = chromadb.PersistentClient(path="rag/chroma_db").get_collection("laws")

    result = laws.query(query_texts=[text], n_results=k)
    ids = result["ids"][0]
    texts = [article[:MAX_CHARS] for article in result["documents"][0]]
    return "\n\n---\n\n".join(texts), ids
