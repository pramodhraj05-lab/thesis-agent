from agents import prompts
from agents.ai import ask_web
from agents.rag import search_laws


def chat_answer(question, history=()):
    law_text, found = search_laws(question, k=4)
    past = "\n".join(f"{role}: {text[:400]}" for role, text in list(history)[-4:]) or "(none)"
    reply, model = ask_web(prompts.CHAT.format(history=past, question=question, law_text=law_text), "answer", "citations")
    return reply, found, model
