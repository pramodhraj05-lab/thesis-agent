from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client()

reply = client.models.generate_content(
    model="gemini-3.8-flash",
    contents="In one sentence, what does GDPR Article 32 require?"
)
print(reply.text)