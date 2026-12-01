"""Law chat: answer a plain-English question using the law text RAG retrieves,
and say which articles the answer is based on."""
from pydantic import BaseModel
from agents.model1_baseline import search_laws
from agents.web_ai import send_web

class ChatReply(BaseModel):
    answer: str
    citations: list[str]

PROMPT = """You are a helpful assistant who explains GDPR, NIS2 and the EU AI Act to hospital staff.
Answer the question in simple words, in at most 150 words, using ONLY the law text below.
If the law text does not answer it, say so. Do not give legal advice.
List the articles you used, in the format "GDPR Art. <number>", "NIS2 Art. <number>", "AI Act Art. <number>".

Earlier conversation:
{history}

Question: {question}

Law text:
{law_text}

Reply with JSON only, in exactly this shape: {{"answer": "...", "citations": ["..."]}}"""

def chat_answer(question, history=()):
    """history = earlier (role, text) pairs; only the last 4 are sent, to stay small."""
    law_text, found = search_laws(question, k=4)
    past = "\n".join(f"{role}: {text[:400]}" for role, text in list(history)[-4:]) or "(none)"
    reply, model = send_web(PROMPT.format(history=past, question=question, law_text=law_text), ChatReply)
    return reply, found, model
