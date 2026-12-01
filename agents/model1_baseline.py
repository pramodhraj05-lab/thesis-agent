import json, os, time
import chromadb
import openai
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()
client = openai.OpenAI(
    api_key=os.environ.get("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
    timeout=120,  # 2-minute limit per request
)
MODEL = "openai/gpt-oss-120b"

class Answer(BaseModel):
    requirements: list[str]
    articles: list[str]

PROMPT = """You are a security compliance assistant for a hospital.
Read the scenario and list:
1. the security requirements needed
2. the EU law articles that require them, from GDPR, NIS2 and the EU AI Act.
Only list articles whose text directly requires the security measure. Do not list articles that are only loosely related.
Write each article in this exact format: "GDPR Art. <number>", "NIS2 Art. <number>", "AI Act Art. <number>".

Scenario: {scenario}"""

JSON_FORMAT = '\n\nReply with JSON only, in exactly this shape: {"requirements": ["..."], "articles": ["..."]}'

MAX_CHARS = 1500   # first 1,500 characters of each retrieved article
_laws = None

def search_laws(scenario, k=5):
    """RAG: find the k law articles closest in meaning to the scenario."""
    global _laws
    if _laws is None:
        _laws = chromadb.PersistentClient(path="rag/chroma_db").get_collection("laws")
    res = _laws.query(query_texts=[scenario], n_results=k)
    docs = [d[:MAX_CHARS] for d in res["documents"][0]]   # keep each article short enough for the model's size limit
    return "\n\n---\n\n".join(docs), res["ids"][0]

def build_prompt(scenario, use_rag=False):
    """Step 1: build the exact text sent to the model. With RAG on, the law text is added."""
    prompt = PROMPT.format(scenario=scenario)
    found = []
    if use_rag:
        law_text, found = search_laws(scenario)
        prompt += "\n\nRelevant law text:\n" + law_text
    return prompt + JSON_FORMAT, found

def send(prompt, schema=Answer, model=MODEL, tries=5, **extra):
    """Step 2: send the prompt to the model (Groq) and get a structured answer back.
    schema = the shape the reply must have (Answer for the experiment).
    The experiment always uses the defaults; the website may pass another model."""
    for attempt in range(tries):
        try:
            reply = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                temperature=0,
                **extra,
            )
            return schema.model_validate_json(reply.choices[0].message.content)
        except (openai.AuthenticationError, openai.PermissionDeniedError, openai.NotFoundError):
            raise  # our mistake (bad key, wrong model name): stop and show it
        except Exception as e:
            if attempt + 1 == tries:
                raise   # out of tries: pass the real error on
            wait = 15 * 2 ** attempt   # 15s, 30s, 60s, 120s, 240s
            print(f"Attempt {attempt + 1} failed ({type(e).__name__}: {str(e)[:150]}), retrying in {wait}s...")
            time.sleep(wait)
    raise RuntimeError("unreachable")

def ask(scenario, use_rag=False):
    prompt, _ = build_prompt(scenario, use_rag)
    return send(prompt)

if __name__ == "__main__":
    tasks = json.load(open("data/benchmark/tasks.json"))
    task = tasks[0]
    print(f"Asking {MODEL}, please wait...")
    answer = ask(task["scenario"])
    print("Scenario:        ", task["scenario"])
    print("AI requirements: ", answer.requirements)
    print("AI articles:     ", answer.articles)
    print("Correct articles:", task["expected_articles"])
