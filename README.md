# Compliance Agent

This is the working prototype behind my MSc Applied Research Project at Dublin Business School.

**Design and Evaluation of an Agentic AI Architecture for Automated Security Requirements Collection and Regulatory Compliance Mapping**
Pramodh Selvaraj (20092022) · Supervisor: Pete Cassidy · January 2027

**Live demo:** LIVE_LINK_HERE (you need a sign-up code to create an account, just ask me)

---

## What this project is about

Hospitals in Europe have to follow three big sets of rules at the same time: the **GDPR**, the **NIS2 Directive** and the **EU AI Act**. Working out which security measures a situation needs, and which article of which law asks for them, is slow and fiddly work that usually needs an expert.

I wanted to see if an agent could help with that. You give it a short hospital scenario, for example *"doctors log in from home to view patient records"*, and it gives you back:

1. the security requirements that situation needs, and
2. the exact law articles that ask for them, like `GDPR Art. 32` or `NIS2 Art. 21`.

The real question was not "can it answer" but **"which design answers best"**. So I built one program with three parts that can each be switched on or off:

| Switch | Off | On |
|---|---|---|
| **RAG** | the model works from memory | the 5 closest law articles (out of 258) are found in a ChromaDB database and added to the question |
| **MCP** | no tools | the agent discovers two tools at run time and uses them to read the official law text before it answers |
| **Multi-agent** | one agent does everything | agent 1 lists the requirements, agent 2 maps them to the laws |

All switches off is the simple baseline. All switches on is the full system. Everything in between shows what each part really adds.

## What I found

I ran every combination (2 × 2 × 2 = 8 setups) on the same 30 hospital scenarios, so 240 answers in total. Each answer was marked against an answer key I wrote before seeing any results.

| Setup | Recall | Precision | F1 |
|---|---|---|---|
| **RAG + MCP (best)** | 0.739 | 0.403 | **0.467** |
| MCP only | 0.678 | 0.378 | 0.449 |
| RAG + MCP + Multi-agent | 0.661 | 0.282 | 0.348 |
| RAG only | 0.522 | 0.284 | 0.317 |
| MCP + Multi-agent | 0.594 | 0.187 | 0.260 |
| **Baseline (all off)** | 0.411 | 0.174 | **0.224** |
| RAG + Multi-agent | 0.494 | 0.164 | 0.224 |
| Multi-agent only | 0.344 | 0.081 | 0.122 |

In plain words:

- **Reading the real law text helps the most.** MCP added about +0.16 to F1 and RAG added about +0.08. Together they doubled the baseline score.
- **A second agent made things worse**, not better (about −0.13 F1), and it was slower and used more tokens.
- **Not a single article was made up** in all 1,421 articles cited. But the agent often listed extra articles that were not really needed, so a person still has to check the answer.

A three-way ANOVA backs this up: MCP, RAG and multi-agent all had a significant effect, with no real interactions between them. The full statistics are in `results/analysis/`.

## The website

I built a small website so the agent can be used and checked by a real person, not just run in a terminal.

| Page | What you can do there |
|---|---|
| **Overview** | A quick summary of the project and the headline numbers |
| **Document mapper** | Upload a hospital policy PDF and map each part of it to law articles |
| **Ask the laws** | Ask a question and get an answer based only on the law text |
| **Scenario lab** | Pick one of the 30 scenarios, flip the three switches, and see the answer, the tools used and where every article came from |
| **Law search** | Search the 258 articles directly |
| **Results** | The experiment results and the chart |
| **Rules page** | A plain summary of what the GDPR and the AI Act expect |
| **Audit log** | Every answer and every human decision, with who did it and when |

A few things are built in on purpose, because compliance answers should never be trusted blindly:

- **Human review:** approve, edit or reject each answer. Editing or rejecting needs a reason.
- **Check the source:** every article links to the official EUR-Lex text, so you can read it yourself.
- **Source tags:** each article shows if it was actually read through MCP, found by RAG, or came from memory.
- **Audit log:** nothing happens without a record.
- **Limited power:** the tools can only read, never change anything, and the agent gets at most six tool rounds.
- **Login:** accounts with hashed passwords, and a sign-up code on the live site.

## How it is built

- **Backend:** Python 3.11 with FastAPI, run by uvicorn (`server.py`)
- **Frontend:** plain HTML, CSS and JavaScript, no framework and no build step (`web/`)
- **Model:** `gpt-oss-120b` through the Groq API, temperature 0, JSON answers
- **RAG:** ChromaDB with the all-MiniLM-L6-v2 embedding model, top 5 articles
- **MCP:** a small MCP server with two read-only tools, `list_articles` and `get_article`
- **Statistics:** pandas and statsmodels (three-way ANOVA, partial eta squared)
- **Hosting:** Docker image built by GitHub Actions, running on Azure Container Apps

I chose Groq because it was fast and cheap enough for a student project. The whole experiment came to around 2.6 million tokens and cost about one US dollar. Running a model locally was not an option on my laptop (not enough storage), and the bigger paid models would have cost many times more.

## Folder structure

```
thesis-agent/
├── server.py                  the website backend (login, all the /api/... routes)
├── reset_password.py          reset a forgotten password from the terminal
├── requirements.txt           exact package versions used in the experiment
├── Dockerfile                 how the app is packaged for the cloud
├── startup.sh                 builds the law database if needed, then starts the site
├── .env.example               the settings you need (copy to .env)
├── CODE_GUIDE.md              a plain walk-through of the code
│
├── agents/                    the brain of the project
│   ├── ai.py                  talks to Groq, retries if it fails, counts tokens
│   ├── prompts.py             every instruction sent to the model, in one place
│   ├── pipeline.py            the three switches: RAG, MCP and multi-agent
│   ├── rag.py                 finds the 5 closest law articles in ChromaDB
│   ├── mcp_agent.py           connects to the MCP server and runs the tool loop
│   ├── laws.py                reads the law PDFs and finds one article and its page
│   ├── scoring.py             recall, precision and F1 against the answer key
│   ├── evidence.py            shows what each tool returned and where each article came from
│   ├── doc_mapper.py          splits an uploaded PDF and maps each part
│   ├── law_chat.py            answers questions using only the law text
│   └── audit.py               writes every action to the audit log
│
├── mcp_servers/
│   └── compliance_tools.py    the MCP server with list_articles and get_article
│
├── rag/
│   ├── build_index.py         run once: loads all 258 articles into ChromaDB
│   └── law_articles.json      a cache of the articles taken from the PDFs
│
├── experiments/
│   ├── run_full.py            the full experiment: 8 setups × 30 scenarios
│   └── analyse.py             the ANOVA, the summary table and the chart
│
├── data/
│   ├── benchmark/
│   │   ├── tasks.json         the 30 scenarios with their answer key
│   │   └── ANSWER_KEY_RULE.md the six rules I used to write the answer key
│   ├── laws/                  official GDPR, NIS2 and AI Act PDFs from EUR-Lex
│   └── samples/               three made-up hospital policies to try the mapper
│
├── results/
│   ├── full/                  the raw answers, one file per setup
│   ├── analysis/              ANOVA table, summary, report and chart
│   └── archive/               early pilot runs, kept for the record
│
├── web/
│   ├── index.html             page layout and login screen
│   ├── style.css              the dark theme
│   └── app.js                 all the pages and buttons
│
└── .github/workflows/
    └── docker.yml             builds the Docker image on every push
```

## Run it on your own computer

You need Python 3.11 or newer and a Groq API key.

```
git clone https://github.com/pramodhraj05-lab/thesis-agent.git
cd thesis-agent
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # put your Groq key in here
python rag/build_index.py     # builds the law database, only needed once
uvicorn server:app --reload
```

Then open **http://127.0.0.1:8000** and create an account. On your own computer no sign-up code is needed.

Forgot your password? Run `python reset_password.py yourname` and pick a new one.

## Run the experiment again

```
python experiments/run_full.py     # all 8 setups on all 30 scenarios
python experiments/analyse.py      # statistics and chart into results/analysis/
```

The answers from my own run are already saved in `results/full/`, so you can look at the analysis without spending any API credit.

## Settings

| Name | What it is for |
|---|---|
| `GROQ_API_KEY` | your Groq key (required) |
| `SESSION_SECRET` | any long random text, keeps logins safe |
| `SIGNUP_CODE` | optional; if set, people need this code to create an account |

Keys and passwords never go into the code. They live in `.env` and `users.toml`, and both are ignored by git.

## A few honest limits

- 30 scenarios is a good start but still small, and I wrote the answer key myself.
- Each setup was run once, with one model.
- All scenarios and sample policies are made up. No real patient or company data was used anywhere.
- The agent is a helper that drafts. It is not a replacement for a compliance expert, and the website is built around that idea.

## Thanks

Thanks to my supervisor, Pete Cassidy, for his guidance and feedback all the way through this project.
