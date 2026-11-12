import json, time
from dotenv import load_dotenv
from google import genai
from google.genai import errors
from pydantic import BaseModel

load_dotenv()
client = genai.Client(http_options={"timeout": 120_000})  # 2-minute limit (in milliseconds)
MODEL = "gemini-3.5-flash"

class Answer(BaseModel):
    requirements: list[str]
    articles: list[str]

PROMPT = """You are a security compliance assistant for a hospital.
Read the scenario and list:
1. the security requirements needed
2. the EU law articles that require them, from GDPR, NIS2 and the EU AI Act.
Write each article in this exact format: "GDPR Art. <number>", "NIS2 Art. <number>", "AI Act Art. <number>".

Scenario: {scenario}"""

def ask(scenario):
    for attempt in range(5):
        try:
            reply = client.models.generate_content(
                model=MODEL,
                contents=PROMPT.format(scenario=scenario),
                config={"response_mime_type": "application/json", "response_schema": Answer},
            )
            return reply.parsed
        except errors.ClientError:
            raise  # our mistake (wrong model name, bad key): stop and show it
        except Exception as e:
            wait = 10 * (attempt + 1)
            print(f"Attempt {attempt + 1} failed ({type(e).__name__}), retrying in {wait}s...")
            time.sleep(wait)
    raise RuntimeError("Gemini failed 5 times in a row")

if __name__ == "__main__":
    tasks = json.load(open("data/benchmark/tasks.json"))
    task = tasks[0]
    answer = ask(task["scenario"])
    print("Asking Gemini, please wait...")
    print("Scenario:        ", task["scenario"])
    print("AI requirements: ", answer.requirements)
    print("AI articles:     ", answer.articles)
    print("Correct articles:", task["expected_articles"])
