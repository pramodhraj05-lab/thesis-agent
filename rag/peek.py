import re
from pypdf import PdfReader

for name in ["gdpr", "nis2", "ai_act"]:
    text = "\n".join(page.extract_text() for page in PdfReader(f"data/laws/{name}.pdf").pages)
    headings = re.findall(r"^Article \d+\s*$", text, flags=re.M)
    print(f"{name}: {len(headings)} article headings found. First: {headings[:2]}  Last: {headings[-2:]}")

start = text.find("Article 14")
print("\nSample from the AI Act:\n", text[start:start + 300])