"""Ask the laws (website): answer a question using only the law text that RAG finds,
and say which articles the answer is based on."""
from agents import prompts
from agents.ai import ask_web
from agents.rag import search_laws


def chat_answer(question, history=()):
    """history = earlier (role, text) pairs. Only the last 4 are sent, to keep it small.
    Returns (answer dict, articles RAG found, model that answered)."""
    law_text, found = search_laws(question, k=4)
    past = "\n".join(f"{role}: {text[:400]}" for role, text in list(history)[-4:]) or "(none)"
    reply, model = ask_web(prompts.CHAT.format(history=past, question=question, law_text=law_text), "answer", "citations")
    return reply, found, model
