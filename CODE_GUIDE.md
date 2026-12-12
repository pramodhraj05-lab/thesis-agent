# Code guide: how the thesis code works

## The idea in one line
A hospital scenario goes in, and the AI says which security rules are needed and which
law articles (GDPR, NIS2, AI Act) ask for them. We test 3 add-ons, each on or off: RAG, MCP and multi-agent.

## The folders

| File | What it does |
|---|---|
| `agents/ai.py` | Talks to the AI (Groq, model gpt-oss-120b). Tries again if it fails. Counts tokens. |
| `agents/prompts.py` | Every instruction we send to the AI, in one place. |
| `agents/rag.py` | **RAG**: finds the 5 law articles closest in meaning (ChromaDB). |
| `agents/mcp_agent.py` | **MCP**: connects to the MCP server, finds its tools, lets the AI use them. |
| `agents/pipeline.py` | **The 3 switches**: one agent or two agents, RAG on/off, MCP on/off. |
| `agents/scoring.py` | Recall, precision and F1 against the answer key. |
| `agents/laws.py` | Reads the official law PDFs and finds one article and its page. |
| `agents/evidence.py` | Proof for the website: what each tool returned and where each article came from. |
| `agents/doc_mapper.py` | Website: maps an uploaded PDF policy to articles. |
| `agents/law_chat.py` | Website: answers a question using only the law text. |
| `agents/audit.py` | Writes every AI answer and human decision to `audit/audit_log.jsonl`. |
| `mcp_servers/compliance_tools.py` | The MCP server with 2 tools: `list_articles` and `get_article`. |
| `rag/build_index.py` | Run once: puts all 258 articles into ChromaDB. |
| `experiments/run_full.py` | The experiment: 8 configurations x 30 scenarios, saved in `results/full/`. |
| `experiments/analyse.py` | The statistics (ANOVA) and the chart, saved in `results/analysis/`. |
| `server.py` | The website's back end (FastAPI). |
| `web/` | The website pages (HTML, CSS, JavaScript). |
| `data/benchmark/tasks.json` | The 30 scenarios and the answer key. |
| `data/laws/` | The official law PDFs from EUR-Lex. |

## What happens in one run (`pipeline.run`)

1. Build the prompt from `prompts.py` with the scenario in it.
2. **RAG on?** `rag.search_laws()` finds the 5 closest articles and adds their text to the prompt.
3. **Multi-agent on?** Agent 1 lists the requirements first. Agent 2 then maps them to articles.
   Off: one agent does both jobs.
4. **MCP on?** The agent that maps to articles gets the tools (`mcp_agent.py`).
   It can call `list_articles` and `get_article` up to 6 times before it answers.
5. The AI answers in JSON: `{"requirements": [...], "articles": [...]}`.
6. `run_full.py` marks the answer with `scoring.py` and saves it.

## How to run it

```
source .venv/bin/activate
uvicorn server:app --reload              # the website, then open http://localhost:8000
python -m experiments.run_full --tasks T01   # a quick test of the experiment
python -m experiments.analyse            # the statistics
```

## The 3 formulas
- recall = correct articles found / all correct articles
- precision = correct articles found / all articles the AI gave
- F1 = 2 x precision x recall / (precision + recall)
