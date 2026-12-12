"""The website's back end (FastAPI).

The browser shows the pages (web/ folder) and asks this server for data at /api/...
This server uses the same AI code as the experiment (agents/ folder).

Start it:  uvicorn server:app --reload     then open http://localhost:8000
"""
import ast
import glob
import hashlib
import hmac
import io
import json
import os
import secrets
import threading
import tomllib
import uuid

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from openai import AuthenticationError, PermissionDeniedError
from pydantic import BaseModel
from starlette.middleware.sessions import SessionMiddleware

from agents.ai import MODEL, WEB_MODELS, AllModelsBusy, short_error, web_settings
from agents.audit import log_event, read_events
from agents.doc_mapper import MAX_PARTS, map_part, read_pdf, split_text
from agents.evidence import article_sources, tool_evidence
from agents.law_chat import chat_answer
from agents.laws import LAWS, load, lookup
from agents.pipeline import config_name, run
from agents.rag import search_laws
from agents.scoring import clean, score
from agents import prompts

app = FastAPI(title="Compliance Agent")
# The login cookie is signed with this secret. Set SESSION_SECRET in .env to stay logged in after a restart.
app.add_middleware(SessionMiddleware, secret_key=os.environ.get("SESSION_SECRET", secrets.token_hex(32)),
                   same_site="lax", max_age=8 * 3600)

SAMPLE_PDF = "data/samples/hospital_security_policy.pdf"
TASKS = json.load(open("data/benchmark/tasks.json"))
DOCS = {}  # uploaded documents, kept in memory while they are mapped: id -> {name, parts}

# Read the 3 official law PDFs in the background when the server starts (takes a few seconds).
threading.Thread(target=lambda: [load(law) for law in LAWS], daemon=True).start()


# ---------- Helpers ----------
def users():
    """Usernames and password hashes, from users.toml (not stored in git)."""
    with open("users.toml", "rb") as f:
        return tomllib.load(f).get("users", {})


def current_user(request):
    """The logged-in user. If nobody is logged in, stop with 'Please log in'."""
    user = request.session.get("user")
    if not user:
        raise HTTPException(401, "Please log in")
    return user


def models_busy(error):
    raise HTTPException(503, f"The AI models are busy: {error}")


# ---------- Login ----------
class Login(BaseModel):
    username: str
    password: str


@app.post("/api/login")
def login(body: Login, request: Request):
    hashed = hashlib.sha256(body.password.encode()).hexdigest()  # we only store the hash, never the password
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
def results_by_config():
    """One row per configuration: mean scores over all saved answers."""
    groups = {}
    for path in glob.glob("results/full/*.json"):
        for r in json.load(open(path)):
            groups.setdefault(r["config"], []).append(r)

    rows = []
    for name, answers in sorted(groups.items()):
        def mean(key):
            return sum(a.get(key, 0) for a in answers) / len(answers)
        rows.append({"run": name, "rag": answers[0]["rag"], "mcp": answers[0]["mcp"], "multi": answers[0]["multi"],
                     "questions": len(answers), "reps": len({a["rep"] for a in answers}),
                     "recall": mean("recall"), "precision": mean("precision"), "f1": mean("f1"),
                     "seconds": mean("seconds"), "tokens": mean("tokens_in") + mean("tokens_out"),
                     "tool_calls": mean("tool_calls")})
    return rows


@app.get("/api/results")
def results(request: Request):
    current_user(request)
    report = "results/analysis/report.txt"
    return {"full": results_by_config(), "report": open(report).read() if os.path.exists(report) else ""}


@app.get("/api/stats")
def stats(request: Request):
    current_user(request)
    best = max((r["f1"] for r in results_by_config()), default=0)
    return {"laws": 3, "articles": 258, "tasks": len(TASKS), "best_f1": best, "events": len(read_events())}


# ---------- Law search (the RAG step on its own) ----------
@app.get("/api/search")
def search(q: str, request: Request):
    current_user(request)
    text, ids = search_laws(q, k=5)
    return [{"id": i, "text": t[:3000]} for i, t in zip(ids, text.split("\n\n---\n\n"))]


# ---------- Ask the laws (chat) ----------
class ChatIn(BaseModel):
    question: str
    history: list[list[str]] = []


@app.post("/api/chat")
def chat(body: ChatIn, request: Request):
    user = current_user(request)
    try:
        reply, found, model = chat_answer(body.question, [tuple(h) for h in body.history])
    except AllModelsBusy as error:
        models_busy(error)
    log_event(user, "chat", {"question": body.question, "retrieved": found, "citations": reply["citations"], "model": model})
    return {"answer": reply["answer"], "citations": reply["citations"], "retrieved": found, "model": model}


# ---------- Scenario lab (the experiment, one step at a time) ----------
@app.get("/api/tasks")
def tasks(request: Request):
    current_user(request)
    return [{"id": t["id"], "scenario": t["scenario"]} for t in TASKS]


class ScenarioIn(BaseModel):
    scenario: str
    rag: bool = False
    mcp: bool = False
    multi: bool = False
    live: bool = False  # False = show the answer saved by the experiment (free and instant)
    task_id: str | None = None


def saved_answer(task_id, rag, mcp, multi):
    """The answer the experiment saved for this task and configuration, or None."""
    path = f"results/full/{config_name(rag, mcp, multi)}_rep1.json"
    if not os.path.exists(path):
        return None
    for row in json.load(open(path)):
        if row["id"] == task_id:
            return row
    return None


def live_answer(scenario, rag, mcp, multi):
    """Run the same pipeline as the experiment now. If one model is busy, try the next one."""
    errors = []
    for model in WEB_MODELS:
        try:
            answer, usage, seconds = run(scenario, rag=rag, mcp=mcp, multi=multi, model=model, tries=1, **web_settings(model))
            return answer, usage, seconds, model
        except (AuthenticationError, PermissionDeniedError):
            raise
        except Exception as error:
            errors.append(f"{model.split('/')[-1]}: {short_error(error)}")
    raise AllModelsBusy(" | ".join(errors))


def prompt_preview(scenario, rag):
    """The exact one-agent prompt, to show on the page (step 1). Returns (prompt, articles RAG found)."""
    prompt = prompts.ONE_AGENT.format(scenario=scenario)
    found = []
    if rag:
        law_text, found = search_laws(scenario)
        prompt += prompts.LAW_TEXT + law_text
    return prompt + prompts.ONE_AGENT_JSON, found


@app.post("/api/scenario")
def scenario(body: ScenarioIn, request: Request):
    user = current_user(request)
    task = next((t for t in TASKS if t["id"] == body.task_id and t["scenario"] == body.scenario), None)
    prompt, found = prompt_preview(body.scenario, body.rag)
    answer = None

    # 1. Saved answer from the experiment (if this is a benchmark task and "live" is off)
    if task and not body.live:
        saved = saved_answer(task["id"], body.rag, body.mcp, body.multi)
        if saved:
            answer = {"requirements": saved["ai_requirements"], "articles": saved["ai_articles"]}
            source = f"saved experiment answer ({saved.get('model', MODEL).split('/')[-1]})"
            trace = saved.get("trace", [])
            cost = {k: saved[k] for k in ("seconds", "calls", "tool_calls", "tokens_in", "tokens_out") if k in saved}

    # 2. Otherwise ask the AI now
    if answer is None:
        try:
            answer, usage, seconds, model = live_answer(body.scenario, body.rag, body.mcp, body.multi)
        except AllModelsBusy as error:
            models_busy(error)
        source = f"live answer ({model.split('/')[-1]})"
        trace = usage.trace
        cost = {"seconds": round(seconds, 1), "calls": usage.calls, "tool_calls": usage.tool_calls,
                "tokens_in": usage.tokens_in, "tokens_out": usage.tokens_out}

    out = {"prompt": prompt, "retrieved": found, "requirements": answer["requirements"], "articles": answer["articles"],
           "source": source, "trace": trace, "cost": cost, "config": config_name(body.rag, body.mcp, body.multi)}

    # 3. Proof: what each tool call returned, and where each article came from
    out["evidence"] = tool_evidence(trace)
    rag_used = found
    for line in trace:
        if line.startswith("RAG: retrieved "):
            rag_used = ast.literal_eval(line[len("RAG: retrieved "):])
    out["sources"] = article_sources(answer["articles"], out["evidence"], rag_used, body.rag)

    # 4. Marking against the answer key (benchmark tasks only)
    if task:
        expected = task["expected_articles"]
        expected_clean = {clean(e) for e in expected}
        given_clean = {clean(a) for a in answer["articles"]}
        recall, precision = score(answer["articles"], expected)
        out.update(expected=expected, recall=recall, precision=precision,
                   key_reasons=task.get("reasons", {}), key_requirements=task.get("expected_requirements", []),
                   marks=[{"article": a, "ok": clean(a) in expected_clean} for a in answer["articles"]],
                   missed=[e for e in expected if clean(e) not in given_clean])

    log_event(user, "scenario_answered", {"scenario": body.scenario[:300], "config": out["config"],
                                          "source": source, "trace": trace, "articles": answer["articles"]})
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

    parts = split_text(text)
    doc_id = uuid.uuid4().hex
    DOCS[doc_id] = {"name": name, "parts": parts[:MAX_PARTS], "sha256": hashlib.sha256(text.encode()).hexdigest()}
    return {"id": doc_id, "name": name, "chars": len(text), "parts": len(DOCS[doc_id]["parts"]),
            "total_parts": len(parts), "preview": text[:4000]}


@app.post("/api/doc/{doc_id}/part/{i}")
def map_doc_part(doc_id: str, i: int, request: Request):
    """The browser asks for one part at a time, so it can show a progress bar."""
    user = current_user(request)
    doc = DOCS.get(doc_id)
    if not doc or not 0 <= i < len(doc["parts"]):
        raise HTTPException(404, "Document part not found (upload it again)")
    try:
        rows, model = map_part(doc["parts"][i])
    except AllModelsBusy as error:
        models_busy(error)
    for row in rows:
        row["Part"] = i
    if i == len(doc["parts"]) - 1:  # last part: write one line to the audit log
        log_event(user, "document_mapped", {"file": doc["name"], "text_sha256": doc["sha256"],
                                            "parts": len(doc["parts"]), "model": model})
    return {"rows": rows, "model": model, "chunk": doc["parts"][i]}


class Review(BaseModel):
    file: str
    rows: list[dict]


@app.post("/api/review")
def review(body: Review, request: Request):
    """Save all human decisions for a document (approved, edited, rejected) in the audit log."""
    user = current_user(request)
    counts = {}
    for row in body.rows:
        decision = row.get("Decision", "Pending")
        counts[decision] = counts.get(decision, 0) + 1
    log_event(user, "human_review_saved", {"file": body.file, "decisions": counts, "rows": body.rows})
    return {"decisions": counts}


# ---------- Verify: the official law text and PDF ----------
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
    if name not in {law["file"] for law in LAWS.values()}:
        raise HTTPException(404, "Unknown law")
    return FileResponse(f"data/laws/{name}.pdf", media_type="application/pdf")


class Verified(BaseModel):
    file: str
    requirement: str
    decision: str
    articles: str
    reason: str = ""  # the reviewer's reason, e.g. "Wrong article"
    note: str = ""    # the reviewer's own words


@app.post("/api/verify")
def verified(body: Verified, request: Request):
    """One row checked in the Verify panel: written to the audit log straight away."""
    user = current_user(request)
    log_event(user, "row_verified", body.model_dump())
    return {"ok": True}


class Feedback(BaseModel):
    where: str  # "chat" or "scenario"
    helpful: bool
    reason: str = ""
    note: str = ""
    question: str = ""
    answer: str = ""
    articles: list[str] = []
    config: str = ""


@app.post("/api/feedback")
def feedback(body: Feedback, request: Request):
    """A reviewer says if an AI answer helped, and if not, why."""
    user = current_user(request)
    data = body.model_dump()
    data["question"] = data["question"][:500]
    data["answer"] = data["answer"][:1500]
    data["note"] = data["note"][:2000]
    log_event(user, "ai_feedback", data)
    return {"ok": True}


# ---------- Audit log ----------
@app.get("/api/audit")
def audit(request: Request):
    current_user(request)
    return list(reversed(read_events()))  # newest first


@app.get("/api/audit/download")
def audit_download(request: Request):
    current_user(request)
    text = "\n".join(json.dumps(e) for e in read_events())
    return PlainTextResponse(text, headers={"Content-Disposition": "attachment; filename=audit_log.jsonl"})


# ---------- The web pages ----------
app.mount("/static", StaticFiles(directory="web"), name="static")


@app.get("/")
def index():
    # no-cache: the browser always loads the newest page after an update
    return FileResponse("web/index.html", headers={"Cache-Control": "no-cache"})
