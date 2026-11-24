from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel

load_dotenv()
client = genai.Client(http_options={"timeout": 60_000})

class Answer(BaseModel):
    articles: list[str]

tests = {
    "A plain":          None,
    "B json only":      {"response_mime_type": "application/json"},
    "C json + schema":  {"response_mime_type": "application/json", "response_schema": Answer},
}

for model in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]:
    for name, config in tests.items():
        try:
            r = client.models.generate_content(model=model, contents="List one GDPR article about security as JSON.", config=config)
            print(model, name, "-> OK")
        except Exception as e:
            print(model, name, "-> FAILED:", str(e)[:90])