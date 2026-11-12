from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client(http_options={"timeout": 60_000})

for model in ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]:
    try:
        reply = client.models.generate_content(model=model, contents="Name one GDPR article about security.")
        print(model, "-> OK:", reply.text[:80])
    except Exception as e:
        print(model, "-> FAILED:", str(e)[:120])