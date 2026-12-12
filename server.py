"""Backend of the website (FastAPI).
The browser (web/ folder) shows the pages; it asks this server for data at /api/...
This server calls the same AI code as the experiment (agents/ folder).

Run:  uvicorn server:app --reload    then open http://localhost:8000
"""
import ast, glob, hashlib, hmac, io, json, os, secrets, threading, tomllib, uuid
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.sessions import SessionMiddleware
from agents.audit import log_event, read_events
from agents.doc_mapper import MAX_CHUNKS, map_chunk, read_pdf, split_text
from agents.law_chat import chat_answer
from agents.law_lookup import LAWS, load, lookup
from agents.evidence import article_sources, tool_evidence
from agents.model1_baseline import MODEL, build_prompt, search_laws
from agents.model1_baseline import Answer
from agents.scoring import norm, score
from agents.web_ai import AllModelsBusy, WEB_MODELS, friendly, send_web
from agents.pipeline import config_name, run
from openai import AuthenticationError, PermissionDeniedError

app = FastAPI(title="Compliance Agent")
# the login cookie is signed with this secret (set SESSION_SECRET in .env to stay logged in across restarts)
app.add_middleware(SessionMiddleware, secret_key=os.environ.get("SESSION_SECRET", secrets.token_hex(32)),
                   same_site="lax", max_age=8 * 3600)

SAMPLE_PDF = "data/samples/hospital_security_policy.pdf"
TASKS = json.load(open("data/benchmark/tasks.json"))
DOCS = {}   # uploaded documents kept in memory while mapping: id -> {name, chunks}

def users():
    """Same usernames and password hashes as before (.streamlit/secrets.toml)."""
    with open(".streamlit/secrets.toml", "rb") as f:
        return tomllib.load(f).get("users", {})

def current_user(request: Request):
    user = request.session.get("user")
    if not user:
        raise HTTPException(401, "Please log in")
    return user

def busy(e):
    raise HTTPException(503, f"The AI models are busy: {e}")

# ---------- Login ----------
class Login(BaseModel):
    username: str
    password: str

@app.post("/api/login")
def login(body: Login, request: Request):
    hashed = hashlib.sha256(body.password.encode()).hexdigest()
    known = users().get(body.username)
    if not known or not hmac.compare_digest(known, hashed):
        raise HTTPException(401, "Wrong username or password")
    request.session["user"] = body.username
    log_event(body.username, "login", {})
    return {"user": body.username}

@app.post("/api/logout")
def logout(request: Request):
    user = request.session.get("user")
    if user:
        log_event(user, "logout", {})
    request.session.clear()
    return {"ok": True}

@app.get("/api/me")
def me(request: Request):
    return {"user": current_user(request), "model": MODEL, "web_models": WEB_MODELS}

# ---------- Overview and results ----------
def result_rows():
    rows = []
    for path in sorted(glob.glob("results/*.json")):
        data = json.load(open(path))
        if not data:
            continue
        r = sum(x["recall"] for x in data) / len(data)
        p = sum(x["precision"] for x in data) / len(data)
        rows.append({"run": os.path.basename(path)[:-5], "questions": len(data), "recall": r,
                     "precision": p, "f1": 2 * r * p / (r + p) if r + p else 0.0})
    return rows

def full_rows():
    """Full experiment: one row per configuration, averaged over tasks and repeats."""
    by = {}
    for path in glob.glob("results/full/*.json"):
        for r in json.load(open(path)):
            by.setdefault(r["config"], []).append(r)
    rows = []
    for name, rs in sorted(by.items()):
        mean = lambda k: sum(x.get(k, 0) for x in rs) / len(rs)
        rows.append({"run": name, "rag": rs[0]["rag"], "mcp": rs[0]["mcp"], "multi": rs[0]["multi"],
                     "questions": len(rs), "reps": len({x["rep"] for x in rs}), "recall": mean("recall"),
                     "precision": mean("precision"), "f1": mean("f1"), "seconds": mean("seconds"),
                     "tokens": mean("tokens_in") + mean("tokens_out"), "tool_calls": mean("tool_calls")})
    return rows

@app.get("/api/results")
def results(request: Request):
    current_user(request)
    report = "results/analysis/report.txt"
    return {"pilot": result_rows(), "full": full_rows(),
            "report": open(report).read() if os.path.exists(report) else ""}

@app.get("/api/stats")
def stats(request: Request):
    current_user(request)
    rows = result_rows()
    return {"laws": 3, "articles": 258, "tasks": len(TASKS),
            "best_f1": max((r["f1"] for r in rows + full_rows()), default=0), "events": len(read_events())}

# ---------- Law search (the RAG step on its own) ----------
@app.get("/api/search")
def search(q: str, request: Request):
    current_user(request)
    text, ids = search_laws(q, k=5)
    return [{"id": i, "text": t[:3000]} for i, t in zip(ids, text.split("\n\n---\n\n"))]

# ---------- Chat ----------
class ChatIn(BaseModel):
    question: str
    history: list[list[str]] = []

@app.post("/api/chat")
def chat(body: ChatIn, request: Request):
    user = current_user(request)
    try:
        reply, found, model = chat_answer(body.question, [tuple(h) for h in body.history])
    except AllModelsBusy as e:
        busy(e)
    log_event(user, "chat", {"question": body.question, "retrieved": found,
                             "citations": reply.citations, "model": model})
    return {"answer": reply.answer, "citations": reply.citations, "retrieved": found, "model": model}

# ---------- Scenario lab (the experiment, step by step) ----------
@app.get("/api/tasks")
def tasks(request: Request):
    current_user(request)
    return [{"id": t["id"], "scenario": t["scenario"]} for t in TASKS]

class ScenarioIn(BaseModel):
    scenario: str
    rag: bool = False
    mcp: bool = False
    multi: bool = False
    live: bool = False
    task_id: str | None = None

def saved_run(task_id, rag, mcp, multi):
    """Replay mode: the answer saved by the experiment for this configuration, if there is one."""
    paths = [f"results/full/{config_name(rag, mcp, multi)}_rep1.json"]
    if not mcp and not multi:   # the first RAG on/off run used the identical single-agent setup
        paths.append(f"results/{'rag-on' if rag else 'rag-off'}.json")
    for path in paths:
        if os.path.exists(path):
            saved = next((r for r in json.load(open(path)) if r["id"] == task_id), None)
            if saved:
                return saved
    return None

def run_web(scenario, rag, mcp, multi):
    """Live run for the website: same pipeline as the experiment, with backup models if one is busy."""
    errors = []
    for model in WEB_MODELS:
        extra = {"reasoning_effort": "low"} if "gpt-oss" in model else {}
        try:
            answer, stats, secs = run(scenario, rag=rag, mcp=mcp, multi=multi, model=model, tries=1, **extra)
            return answer, stats, secs, model
        except (AuthenticationError, PermissionDeniedError):
            raise
        except Exception as e:
            errors.append(f"{model.split('/')[-1]}: {friendly(e)}")
    raise AllModelsBusy(" | ".join(errors))

@app.post("/api/scenario")
def scenario(body: ScenarioIn, request: Request):
    user = current_user(request)
    task = next((t for t in TASKS if t["id"] == body.task_id and t["scenario"] == body.scenario), None)
    prompt, found = build_prompt(body.scenario, body.rag)
    answer, source, trace, cost = None, None, [], {}
    if task and not body.live:
        saved = saved_run(task["id"], body.rag, body.mcp, body.multi)
        if saved:
            answer = Answer(requirements=saved["ai_requirements"], articles=saved["ai_articles"])
            source = f"saved experiment answer ({saved.get('model', MODEL).split('/')[-1]})"
            trace = saved.get("trace", [])
            cost = {k: saved[k] for k in ("seconds", "calls", "tool_calls", "tokens_in", "tokens_out") if k in saved}
    if answer is None:
        try:
            answer, stats, secs, model = run_web(body.scenario, body.rag, body.mcp, body.multi)
        except AllModelsBusy as e:
            busy(e)
        source, trace = f"live answer ({model.split('/')[-1]})", stats.trace
        cost = {"seconds": round(secs, 1), "calls": stats.calls, "tool_calls": stats.tool_calls,
                "tokens_in": stats.tokens_in, "tokens_out": stats.tokens_out}
    out = {"prompt": prompt, "retrieved": found, "requirements": answer.requirements,
           "articles": answer.articles, "source": source, "trace": trace, "cost": cost,
           "config": config_name(body.rag, body.mcp, body.multi)}
    out["evidence"] = tool_evidence(trace)    # what each MCP tool call returned
    rag_used = next((ast.literal_eval(t[len("RAG: retrieved "):]) for t in trace if t.startswith("RAG: retrieved ")), found)
    out["sources"] = article_sources(answer.articles, out["evidence"], rag_used, body.rag)
    if task:
        expected = task["expected_articles"]
        got = {norm(a) for a in answer.articles}
        recall, precision = score(answer.articles, expected)
        out.update(expected=expected, recall=recall, precision=precision,
                   key_reasons=task.get("reasons", {}), key_requirements=task.get("expected_requirements", []),
                   marks=[{"article": a, "ok": norm(a) in {norm(e) for e in expected}} for a in answer.articles],
                   missed=[e for e in expected if norm(e) not in got])
    log_event(user, "scenario_answered", {"scenario": body.scenario[:300], "config": out["config"],
                                          "source": source, "trace": trace, "articles": answer.articles})
    return out

# ---------- Document mapper (upload a PDF, map it part by part) ----------
@app.post("/api/doc")
async def upload_doc(request: Request, file: UploadFile | None = File(None), sample: bool = Form(False)):
    current_user(request)
    if sample:
        name, text = os.path.basename(SAMPLE_PDF), read_pdf(SAMPLE_PDF)
    elif file is not None:
        if not file.filename.lower().endswith(".pdf"):
            raise HTTPException(400, "Please upload a PDF file")
        name, text = file.filename, read_pdf(io.BytesIO(await file.read()))
    else:
        raise HTTPException(400, "No file")
    if not text.strip():
        raise HTTPException(400, "No text found in this PDF (it may be a scanned image)")
    chunks = split_text(text)
    doc_id = uuid.uuid4().hex
    DOCS[doc_id] = {"name": name, "chunks": chunks[:MAX_CHUNKS],
                    "sha256": hashlib.sha256(text.encode()).hexdigest()}
    return {"id": doc_id, "name": name, "chars": len(text), "parts": len(DOCS[doc_id]["chunks"]),
            "total_parts": len(chunks), "preview": text[:4000]}

@app.post("/api/doc/{doc_id}/part/{i}")
def map_part(doc_id: str, i: int, request: Request):
    """The browser calls this once per part, so it can show a progress bar."""
    user = current_user(request)
    doc = DOCS.get(doc_id)
    if not doc or not 0 <= i < len(doc["chunks"]):
        raise HTTPException(404, "Document part not found (upload it again)")
    try:
        rows, model = map_chunk(doc["chunks"][i])
    except AllModelsBusy as e:
        busy(e)
    for r in rows:
        r["Part"] = i
    if i == len(doc["chunks"]) - 1:
        log_event(user, "document_mapped", {"file": doc["name"], "text_sha256": doc["sha256"],
                                            "parts": len(doc["chunks"]), "model": model})
    return {"rows": rows, "model": model, "chunk": doc["chunks"][i]}

class Review(BaseModel):
    file: str
    rows: list[dict]

@app.post("/api/review")
def review(body: Review, request: Request):
    user = current_user(request)
    counts = {}
    for r in body.rows:
        counts[r.get("Decision", "Pending")] = counts.get(r.get("Decision", "Pending"), 0) + 1
    log_event(user, "human_review_saved", {"file": body.file, "decisions": counts, "rows": body.rows})
    return {"decisions": counts}

# ---------- Verify: official law text and PDF ----------
# read the 3 official PDFs in the background at start-up (takes a few seconds)
threading.Thread(target=lambda: [load(law) for law in LAWS], daemon=True).start()

@app.get("/api/article")
def article(ref: str, request: Request):
    current_user(request)
    found = lookup(ref)
    if not found:
        raise HTTPException(404, f"{ref} was not found in the official GDPR, NIS2 or AI Act text")
    return found

@app.get("/api/law-pdf/{name}")
def law_pdf(name: str, request: Request):
    current_user(request)
    if name not in {v["file"] for v in LAWS.values()}:
        raise HTTPException(404, "Unknown law")
    return FileResponse(f"data/laws/{name}.pdf", media_type="application/pdf")

class Verified(BaseModel):
    file: str
    requirement: str
    decision: str
    articles: str
    reason: str = ""   # reviewer's feedback category, e.g. "Wrong article"
    note: str = ""     # reviewer's own explanation, free text

@app.post("/api/verify")
def verified(body: Verified, request: Request):
    """One row checked in the Verify panel: logged straight away."""
    user = current_user(request)
    log_event(user, "row_verified", body.model_dump())
    return {"ok": True}

class Feedback(BaseModel):
    where: str              # "chat" or "scenario"
    helpful: bool
    reason: str = ""
    note: str = ""
    question: str = ""
    answer: str = ""
    articles: list[str] = []
    config: str = ""

@app.post("/api/feedback")
def feedback(body: Feedback, request: Request):
    """A reviewer says whether an AI answer helped and, if not, why (kept for review and improvement)."""
    user = current_user(request)
    data = body.model_dump()
    data["question"], data["answer"], data["note"] = data["question"][:500], data["answer"][:1500], data["note"][:2000]
    log_event(user, "ai_feedback", data)
    return {"ok": True}

# ---------- Audit log ----------
@app.get("/api/audit")
def audit(request: Request):
    current_user(request)
    return list(reversed(read_events()))

@app.get("/api/audit/download")
def audit_download(request: Request):
    current_user(request)
    body = "\n".join(json.dumps(e) for e in read_events())
    return PlainTextResponse(body, headers={"Content-Disposition": "attachment; filename=audit_log.jsonl"})

# ---------- The pages themselves ----------
app.mount("/static", StaticFiles(directory="web"), name="static")

@app.get("/")
def index():
    # no-cache: the browser always asks for the newest page after an update
    return FileResponse("web/index.html", headers={"Cache-Control": "no-cache"})
