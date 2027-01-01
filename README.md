---
title: Compliance Agent
emoji: 🛡️
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# Compliance Agent

MSc Applied Research Project, Dublin Business School (Pramodh Selvaraj, 20092022).

**Design and Evaluation of an Agentic AI Architecture for Automated Security Requirements Collection and Regulatory Compliance Mapping**

An AI agent reads a hospital security scenario, lists the security requirements, and maps them to the articles of the GDPR, NIS2 and the EU AI Act. Three parts can be switched on or off and were tested in a full factorial experiment (8 setups x 30 scenarios):

- **RAG**: finds the 5 closest law articles in ChromaDB
- **MCP**: the agent finds and uses tools at run time to read the official law text
- **Multi-agent**: one agent for requirements, a second agent for compliance

The website adds human review, source checks, an audit log and a GDPR / AI Act information page.

## Run it on your computer

```
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then put your Groq API key in .env
python rag/build_index.py   # once, builds the law database
uvicorn server:app --reload
```

Open http://127.0.0.1:8000 and create an account. To reset a forgotten password: `python reset_password.py <username>`

## Files

See `CODE_GUIDE.md` for what each file does. Experiment results are in `results/`.
