# 🛡️ Compliance Agent

An agent that reads a hospital security scenario, works out the security requirements it needs, and maps each one to the right article of the **GDPR**, the **NIS2 Directive** and the **EU AI Act**. Built as my MSc Applied Research Project at Dublin Business School.

**Thesis:** Design and Evaluation of an Agentic AI Architecture for Automated Security Requirements Collection and Regulatory Compliance Mapping
**Author:** Pramodh Selvaraj (20092022) · **Supervisor:** Pete Cassidy · January 2027

---

## 🚀 Live Demo

| Service | URL |
|--------|-----|
| Web app | https://compliance-agent.ashyisland-23e49e44.germanywestcentral.azurecontainerapps.io/ |
| Source code | https://github.com/pramodhraj05-lab/thesis-agent |

**Sign up:** click *Create an account*. A sign-up code is needed on the live site, just ask me for it.
The app goes to sleep when nobody is using it, so the first load can take a minute.

---

## 💡 The Idea

Working out which security measures a hospital needs, and which law article asks for each one, is slow work that usually needs an expert. I wanted to find out which agent design does this best, so I built one program with three parts that can each be switched on or off:

| Switch | Off | On |
|--------|-----|----|
| **RAG** | works from memory | finds the 5 closest law articles (out of 258) in ChromaDB and adds them to the question |
| **MCP** | no tools | discovers two tools at run time and reads the official law text before answering |
| **Multi-agent** | one agent does everything | agent 1 lists the requirements, agent 2 maps them to the laws |

All off is the baseline. All on is the full system. Testing every mix shows what each part really adds.

---

## 📋 Features

- 🗂️ **Document mapper:** upload a hospital policy PDF and map each part to law articles
- 💬 **Ask the laws:** ask a question and get an answer based only on the law text
- 🧪 **Scenario lab:** pick one of 30 scenarios, flip the three switches and compare the answers
- 🔎 **Law search:** search all 258 articles of the three laws
- 📊 **Results:** the full experiment results and chart
- 📘 **Rules page:** a plain summary of what the GDPR and the AI Act expect
- ✅ **Human review:** approve, edit or reject every answer, with a reason for edits and rejections
- 🔗 **Check the source:** every article opens at the official EUR-Lex text
- 🏷️ **Source tags:** shows if an article was read through MCP, found by RAG, or came from memory
- 🧾 **Audit log:** every answer and every human decision, with who and when
- 🔐 **Accounts:** sign up, log in, hashed passwords, and a reset script for forgotten passwords

---

## 📈 Results

8 setups × 30 scenarios = 240 answers, each marked against an answer key written before any results were seen.

| Setup | Recall | Precision | F1 |
|-------|--------|-----------|----|
| **RAG + MCP (best)** | 0.739 | 0.403 | **0.467** |
| MCP only | 0.678 | 0.378 | 0.449 |
| RAG + MCP + Multi-agent | 0.661 | 0.282 | 0.348 |
| RAG only | 0.522 | 0.284 | 0.317 |
| MCP + Multi-agent | 0.594 | 0.187 | 0.260 |
| **Baseline (all off)** | 0.411 | 0.174 | **0.224** |
| RAG + Multi-agent | 0.494 | 0.164 | 0.224 |
| Multi-agent only | 0.344 | 0.081 | 0.122 |

- **Reading the real law text helps most:** MCP added about +0.16 F1 and RAG about +0.08. Together they doubled the baseline.
- **A second agent made it worse** (about −0.13 F1), and slower.
- **Zero made-up articles** out of 1,421 cited, but extra articles were common, so a person still needs to check.
- A three-way ANOVA confirmed all three effects, with no real interactions. Details in `results/analysis/`.

---

## 🛠️ Tech Stack

**Backend**
- Python 3.11 + FastAPI, served by uvicorn
- Session login with hashed passwords

**Frontend**
- Plain HTML, CSS and JavaScript (no framework, no build step)

**Language model**
- `gpt-oss-120b` via the Groq API (temperature 0, JSON answers)

**Retrieval and tools**
- ChromaDB with the all-MiniLM-L6-v2 embedding model (RAG)
- MCP server with two read-only tools: `list_articles` and `get_article`

**Statistics**
- pandas + statsmodels (three-way ANOVA, partial eta squared), matplotlib

**DevOps**
- Docker image built by GitHub Actions and stored in GitHub Packages
- Hosted on Azure Container Apps (Germany West Central)

**Data**
- Official GDPR, NIS2 and AI Act PDFs from EUR-Lex
- 30 made-up hospital scenarios with a written answer key

---

## 📁 Project Structure

```
thesis-agent/
├── server.py                    # Website backend: login and all /api routes
├── reset_password.py            # Reset a forgotten password from the terminal
├── requirements.txt             # Exact package versions used in the experiment
├── Dockerfile                   # Packages the app for the cloud
├── startup.sh                   # Builds the law database if missing, then starts the site
├── .env.example                 # Settings template (copy to .env)
├── CODE_GUIDE.md                # Plain walk-through of the code
│
├── agents/                      # The core of the project
│   ├── ai.py                    # Talks to Groq, retries on failure, counts tokens
│   ├── prompts.py               # Every instruction sent to the model
│   ├── pipeline.py              # The three switches: RAG, MCP, multi-agent
│   ├── rag.py                   # Finds the 5 closest law articles
│   ├── mcp_agent.py             # Connects to the MCP server and runs the tool loop
│   ├── laws.py                  # Reads the law PDFs, finds an article and its page
│   ├── scoring.py               # Recall, precision and F1
│   ├── evidence.py              # What each tool returned, where each article came from
│   ├── doc_mapper.py            # Splits an uploaded PDF and maps each part
│   ├── law_chat.py              # Answers questions from the law text only
│   └── audit.py                 # Writes every action to the audit log
│
├── mcp_servers/
│   └── compliance_tools.py      # MCP server: list_articles, get_article
│
├── rag/
│   ├── build_index.py           # Loads all 258 articles into ChromaDB
│   └── law_articles.json        # Cache of articles taken from the PDFs
│
├── experiments/
│   ├── run_full.py              # Full experiment: 8 setups x 30 scenarios
│   └── analyse.py               # ANOVA, summary table and chart
│
├── data/
│   ├── benchmark/
│   │   ├── tasks.json           # 30 scenarios with the answer key
│   │   └── ANSWER_KEY_RULE.md   # The six rules used to write the answer key
│   ├── laws/                    # GDPR, NIS2 and AI Act PDFs (EUR-Lex)
│   └── samples/                 # 3 made-up hospital policies for the mapper
│
├── results/
│   ├── full/                    # Raw answers, one file per setup
│   ├── analysis/                # ANOVA table, summary, report, chart
│   └── archive/                 # Early pilot runs
│
├── web/
│   ├── index.html               # Page layout and login screen
│   ├── style.css                # Dark theme
│   └── app.js                   # All pages and buttons
│
└── .github/workflows/
    └── docker.yml               # Builds the Docker image on every push
```

---

## ⚙️ Local Setup

### Prerequisites
- Python 3.11 or newer
- A Groq API key

### 1. Clone the repo
```bash
git clone https://github.com/pramodhraj05-lab/thesis-agent.git
cd thesis-agent
```

### 2. Install
```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Add your settings
```bash
cp .env.example .env
# Put your Groq key in .env
```

### 4. Build the law database (once)
```bash
python rag/build_index.py
```

### 5. Start the app
```bash
uvicorn server:app --reload
```
Open **http://127.0.0.1:8000** and create an account. No sign-up code is needed locally.

### Environment Variables

```env
GROQ_API_KEY=your_groq_key
SESSION_SECRET=any_long_random_text
SIGNUP_CODE=optional_code_for_new_accounts
```

### Forgot your password?
```bash
python reset_password.py yourname
```

---

## 🧪 Running the Experiment

```bash
python experiments/run_full.py     # all 8 setups on all 30 scenarios
python experiments/analyse.py      # statistics and chart into results/analysis/
```

My own run is already saved in `results/full/`, so you can look at the analysis without spending any API credit.

---

## 🔒 Security

- Passwords stored as hashes, never in plain text
- Keys and passwords live in `.env` and `users.toml`, both ignored by git
- Sign-up code on the live site so only invited people can create accounts
- MCP tools are read-only, with at most six tool rounds per answer
- Every answer and decision is saved in the audit log
- Only public law text and made-up scenarios; no real patient or company data

---

## 📦 CI/CD Pipeline

GitHub Actions workflow (`.github/workflows/docker.yml`):
- Triggers on every push to `main`
- Builds the Docker image, including the law database
- Pushes it to GitHub Packages (`ghcr.io/pramodhraj05-lab/thesis-agent`)
- Azure Container Apps runs the image; restarting the revision picks up a new build

---

## ⚠️ Limits

- 30 scenarios is a good start but still small, and I wrote the answer key myself
- Each setup was run once, with one model
- The agent drafts answers. It does not replace a compliance expert, and the website is built around that idea

---

## 🙏 Thanks

Thanks to my supervisor, Pete Cassidy, for his guidance and feedback throughout this project.
