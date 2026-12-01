import glob, hashlib, hmac, io, json, os
from types import SimpleNamespace
import pandas as pd
import streamlit as st
import ui_style as ui
from agents.audit import log_event, read_events
from agents.doc_mapper import MAX_CHUNKS, map_document, read_pdf
from agents.law_chat import chat_answer
from agents.model1_baseline import MODEL, build_prompt, send, search_laws
from agents.scoring import norm, score

st.set_page_config(page_title="Compliance Agent", page_icon="🛡️", layout="wide")
ui.apply()
SAMPLE_PDF = "data/samples/hospital_security_policy.pdf"

# ---------- Login ----------
def check_login(username, password):
    users = st.secrets.get("users", {})
    hashed = hashlib.sha256(password.encode()).hexdigest()
    return username in users and hmac.compare_digest(users[username], hashed)

if not st.session_state.get("user"):
    _, mid, _ = st.columns([1, 1.3, 1])
    with mid:
        st.markdown("<div style='height:6vh'></div>", unsafe_allow_html=True)
        ui.hero("🛡️ Compliance Agent", "Security requirements and EU law mapping for hospitals. Please log in.")
        with st.form("login"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Log in", type="primary", width="stretch"):
                if check_login(username, password):
                    st.session_state.user = username
                    log_event(username, "login", {})
                    st.rerun()
                else:
                    st.error("Wrong username or password")
        st.caption("GDPR · NIS2 · EU AI Act")
    st.stop()

user = st.session_state.user

# ---------- Sidebar ----------
PAGES = ["🏠 Overview", "📄 Document mapper", "💬 Ask the laws", "🧪 Scenario lab",
         "📚 Law search", "📊 Results", "🧾 Audit log"]
with st.sidebar:
    st.markdown("## 🛡️ Compliance Agent")
    st.caption("Agentic AI for security compliance")
    page = st.radio("Menu", PAGES, label_visibility="collapsed")
    st.divider()
    st.caption(f"👤 Logged in as **{user}**")
    st.caption(f"🤖 Model: {MODEL.split('/')[-1]} on Groq")
    if st.button("Log out", width="stretch"):
        log_event(user, "logout", {})
        st.session_state.clear()
        st.rerun()

tasks = json.load(open("data/benchmark/tasks.json"))
examples = {f"{t['id']}: {t['scenario']}": t for t in tasks}
OWN = "(write my own)"

def saved_answer(task_id, use_rag):
    """Replay mode: the answer saved by the experiment run, if there is one."""
    path = f"results/{'rag-on' if use_rag else 'rag-off'}.json"
    if not os.path.exists(path):
        return None
    for r in json.load(open(path)):
        if r["id"] == task_id:
            return SimpleNamespace(requirements=r["ai_requirements"], articles=r["ai_articles"])
    return None

def result_rows():
    rows = []
    for path in sorted(glob.glob("results/*.json")):
        data = json.load(open(path))
        if not data:
            continue
        recall = sum(r["recall"] for r in data) / len(data)
        precision = sum(r["precision"] for r in data) / len(data)
        f1 = 2 * recall * precision / (recall + precision) if recall + precision else 0.0
        rows.append({"Run": os.path.basename(path).replace(".json", ""), "Questions": len(data),
                     "Recall": recall, "Precision": precision, "F1": f1})
    return rows

# ---------- Page: Overview ----------
if page == "🏠 Overview":
    ui.hero("Agentic AI for security compliance",
            "Upload a policy or describe a situation. The system finds the security requirements and maps them "
            "to the exact GDPR, NIS2 and EU AI Act articles, with the law text it used and a human check at the end.")
    rows = result_rows()
    best = max((r["F1"] for r in rows), default=0)
    k = st.columns(4)
    for col, (v, l) in zip(k, [("3", "EU laws"), ("258", "law articles indexed"),
                               (str(len(tasks)), "benchmark scenarios"), (f"{best:.2f}", "best F1 so far")]):
        col.markdown(ui.kpi(v, l), unsafe_allow_html=True)

    st.markdown("#### How a request flows through the system")
    st.markdown(ui.flow([("1 · Input", "PDF, question or scenario"),
                         ("2 · Retrieve", "RAG finds closest articles"),
                         ("3 · Reason", "AI model maps requirements"),
                         ("4 · Check", "grounding + scoring"),
                         ("5 · Human review", "approve / reject"),
                         ("6 · Audit log", "every step recorded")]), unsafe_allow_html=True)

    st.markdown("#### What you can do here")
    c = st.columns(3)
    c[0].markdown(ui.card("📄", "Document mapper", "Upload a security policy PDF. Get a table of requirements mapped to law articles, review it, download it."), unsafe_allow_html=True)
    c[1].markdown(ui.card("💬", "Ask the laws", "Chat in plain English. Answers come only from the official law text and cite the articles."), unsafe_allow_html=True)
    c[2].markdown(ui.card("🧪", "Scenario lab", "See the experiment step by step: the prompt, the retrieved law, the answer and its score."), unsafe_allow_html=True)
    st.markdown("<div style='height:.8rem'></div>", unsafe_allow_html=True)
    c = st.columns(3)
    c[0].markdown(ui.card("📚", "Law search", "Try the retrieval step on its own and read the articles it finds."), unsafe_allow_html=True)
    c[1].markdown(ui.card("📊", "Results", "Recall, precision and F1 for each experiment configuration."), unsafe_allow_html=True)
    c[2].markdown(ui.card("🧾", "Audit log", "Every AI action and human decision, with time and user (AI Act Art. 12 and 14)."), unsafe_allow_html=True)

    with st.expander("ℹ️ The research question behind this site"):
        st.markdown("""
**RQ1:** Does an architecture with RAG, tool discovery (MCP) and multiple agents map security requirements to law articles more reliably than a single AI model?
Each part is a switch. The same 30 scenarios are run with every switch combination and scored against a fixed answer key.

**RQ2:** Which safeguards (human oversight, grounding, auditability) does such a system need under the EU AI Act?
This site shows them: the grounding check, the human review step and the audit log.
""")

# ---------- Page: Document mapper ----------
elif page == "📄 Document mapper":
    ui.hero("📄 Document mapper", "Upload a security policy or requirements document (PDF). The AI finds each "
            "security requirement and maps it to the law articles behind it.", tag="Requirements collection")
    st.warning("Use public or synthetic documents only. Do not upload confidential company or patient data.", icon="🔒")
    up = st.file_uploader("Upload a PDF", type=["pdf"])
    use_sample = os.path.exists(SAMPLE_PDF) and st.button("Or try the sample hospital policy")

    key = f"{up.name}-{up.size}" if up else ("sample" if use_sample else None)
    if key and key != st.session_state.get("doc_key"):   # only when a NEW file is chosen
        st.session_state.doc_key = key
        name = up.name if up else os.path.basename(SAMPLE_PDF)
        text = read_pdf(io.BytesIO(up.getvalue()) if up else SAMPLE_PDF)
        if not text.strip():
            st.error("No text found in this PDF (it may be a scanned image).")
            st.stop()
        st.session_state.doc = {"name": name, "text": text}
        st.session_state.pop("doc_rows", None)

    doc = st.session_state.get("doc")
    if doc:
        st.success(f"**{doc['name']}** loaded · {len(doc['text']):,} characters")
        with st.expander("See the text read from the PDF"):
            st.text(doc["text"][:5000])
        st.caption(f"Free-tier limit: the first {MAX_CHUNKS} parts of the document are mapped. "
                   "If the model is busy, the site waits and retries automatically.")
        if st.button("🔍 Map to GDPR, NIS2 and AI Act", type="primary"):
            bar = st.progress(0.0, text="Reading the document part by part...")
            try:
                rows, parts = map_document(doc["text"], progress=lambda i, n: bar.progress(i / n, text=f"Part {i} of {n} mapped"))
            except Exception as e:
                st.error(f"The AI model did not answer ({e}). Please try again in a few minutes.")
                st.stop()
            for r in rows:
                r["Decision"] = "Pending"
            st.session_state.doc_rows = rows
            log_event(user, "document_mapped", {
                "file": doc["name"], "text_sha256": hashlib.sha256(doc["text"].encode()).hexdigest(),
                "parts": parts, "requirements_found": len(rows), "model": MODEL})

    rows = st.session_state.get("doc_rows")
    if rows is not None:
        if not rows:
            st.info("No security requirements were found in this document.")
        else:
            df = pd.DataFrame(rows)
            grounded = df["Grounded"].mean()
            m = st.columns(3)
            m[0].metric("Requirements found", len(df))
            m[1].metric("Articles cited", len({a.strip() for s in df["Articles"] for a in s.split(",") if a.strip()}))
            m[2].metric("Grounded in retrieved law", f"{grounded:.0%}")

            st.markdown("#### Human review")
            st.caption("Check each row. Change the decision, and edit the articles if they are wrong. "
                       "✅ Grounded means every cited article was in the law text the AI was given.")
            edited = st.data_editor(
                df[["Decision", "Requirement", "Articles", "Reason", "Grounded"]],
                hide_index=True, width="stretch", key="review",
                disabled=["Requirement", "Reason", "Grounded"],
                column_config={
                    "Decision": st.column_config.SelectboxColumn(options=["Pending", "Approved", "Rejected", "Edited"], width="small"),
                    "Requirement": st.column_config.TextColumn(width="large"),
                    "Articles": st.column_config.TextColumn(width="medium"),
                    "Reason": st.column_config.TextColumn(width="large"),
                    "Grounded": st.column_config.CheckboxColumn(width="small"),
                })
            a, b = st.columns(2)
            if a.button("💾 Save review to audit log", type="primary", width="stretch"):
                counts = edited["Decision"].value_counts().to_dict()
                log_event(user, "human_review_saved", {"file": doc["name"] if doc else "", "decisions": counts,
                                                      "rows": edited.to_dict(orient="records")})
                st.success(f"Review saved: {counts}")
            b.download_button("⬇️ Download mapping (CSV)", edited.to_csv(index=False).encode(),
                              file_name="compliance_mapping.csv", mime="text/csv", width="stretch")

            st.markdown("#### By law")
            per_law = {"GDPR": 0, "NIS2": 0, "AI Act": 0}
            for s in edited["Articles"]:
                for art in s.split(","):
                    for law in per_law:
                        if art.strip().lower().startswith(law.lower()):
                            per_law[law] += 1
            st.bar_chart(pd.Series(per_law, name="Citations"))

# ---------- Page: Ask the laws (chat) ----------
elif page == "💬 Ask the laws":
    ui.hero("💬 Ask the laws", "Ask a question in plain English. The answer is built only from the official "
            "GDPR, NIS2 and AI Act text, and shows which articles it used.", tag="Grounded chat")
    st.session_state.setdefault("chat", [])
    if not st.session_state.chat:
        st.caption("Try: *How fast must a hospital report a data breach?* · *Does an AI triage tool need human oversight?*")
    for msg in st.session_state.chat:
        with st.chat_message(msg["role"]):
            st.markdown(msg["text"])
            if msg.get("cites"):
                st.markdown(ui.badges(msg["cites"]), unsafe_allow_html=True)
    question = st.chat_input("Ask about GDPR, NIS2 or the EU AI Act...")
    if question:
        st.session_state.chat.append({"role": "user", "text": question})
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("Searching the laws and thinking..."):
                try:
                    history = [(m["role"], m["text"]) for m in st.session_state.chat[:-1]]
                    reply, found, _ = chat_answer(question, history)
                    text, cites = reply.answer, reply.citations
                except Exception as e:
                    text, cites, found = f"The AI model is busy right now ({e}). Please try again in a minute.", [], []
            st.markdown(text)
            if cites:
                st.markdown(ui.badges(cites), unsafe_allow_html=True)
            if found:
                st.caption("Law text retrieved: " + ", ".join(found))
        st.session_state.chat.append({"role": "assistant", "text": text, "cites": cites})
        log_event(user, "chat", {"question": question, "retrieved": found, "citations": cites})
    if st.session_state.chat and st.button("🗑️ Clear chat"):
        st.session_state.chat = []
        st.rerun()
    st.caption("This is a research prototype, not legal advice.")

# ---------- Page: Scenario lab ----------
elif page == "🧪 Scenario lab":
    ui.hero("🧪 Scenario lab", "The experiment, step by step: pick a scenario, switch RAG on or off, and see "
            "exactly what the AI model receives, answers, and how it is scored.", tag="Experiment")
    choice = st.selectbox("Pick a benchmark question, or write your own", [OWN] + list(examples))
    scenario = st.text_area("Hospital scenario", value="" if choice == OWN else examples[choice]["scenario"], height=90)
    use_rag = st.toggle("📚 RAG: let the AI read the law first", value=False)

    is_benchmark = choice != OWN and scenario == examples[choice]["scenario"]
    if is_benchmark:
        mode = st.radio("Answer source", ["⚡ Saved answer from the experiment (instant)", "🌐 Live: ask the model now"], horizontal=True)
        live = mode.startswith("🌐")
    else:
        live = True
        st.caption("Your own question is always answered live by the AI model.")

    if st.button("Ask the AI", type="primary", disabled=not scenario.strip()):
        st.subheader("Step 1 · Build the prompt")
        prompt, found = build_prompt(scenario, use_rag)
        if use_rag:
            st.markdown("RAG searched the laws and found: " + ui.badges(found), unsafe_allow_html=True)
        else:
            st.write("RAG is off, so the AI answers from memory only.")
        with st.expander("See the exact text sent to the AI model"):
            st.text(prompt[:6000])

        st.subheader("Step 2 · Ask the AI model")
        answer = None
        if live:
            with st.spinner("Waiting for the AI model..."):
                try:
                    answer = send(prompt)
                    st.success("Live answer from the AI model")
                except Exception as e:
                    st.warning(f"The AI model did not answer live ({e}).")
        if answer is None and is_benchmark:
            answer = saved_answer(examples[choice]["id"], use_rag)
            if answer:
                st.info("⚡ Showing the answer saved during the experiment run.")
        if answer is None:
            st.error("No answer available: the AI model is busy and there is no saved answer for this question. Try again in a few minutes.")
            st.stop()
        log_event(user, "scenario_answered", {"scenario": scenario[:300], "rag": use_rag, "live": live,
                                             "retrieved": found, "articles": answer.articles})

        st.subheader("Step 3 · The answer")
        expected = examples[choice]["expected_articles"] if is_benchmark else None
        left, right = st.columns(2)
        left.markdown("**Security requirements**")
        for r in answer.requirements:
            left.markdown(f"- {r}")
        right.markdown("**Law articles**")
        lower_expected = [norm(e) for e in expected] if expected else []
        for a in answer.articles:
            if not expected:
                right.markdown(f"- {a}")
            elif norm(a) in lower_expected:
                right.markdown(f"- ✅ {a}")
            else:
                right.markdown(f"- ➕ {a} *(not in answer key)*")
        if expected:
            found_ai = {norm(a) for a in answer.articles}
            for e in expected:
                if norm(e) not in found_ai:
                    right.markdown(f"- ❌ {e} *(missed)*")

            st.subheader("Step 4 · Marking")
            recall, precision = score(answer.articles, expected)
            c1, c2 = st.columns(2)
            c1.metric("Recall (found the right ones)", f"{recall:.0%}")
            c2.metric("Precision (answers that were right)", f"{precision:.0%}")

# ---------- Page: Law search ----------
elif page == "📚 Law search":
    ui.hero("📚 Law search", "This is exactly what RAG does before the AI answers: find the 5 articles "
            "closest in meaning to your words, out of 258.", tag="Retrieval")
    query = st.text_input("What are you looking for?", "report a data breach within 72 hours")
    if query.strip():
        text, ids = search_laws(query, k=5)
        st.markdown(ui.badges(ids), unsafe_allow_html=True)
        for art_id, body in zip(ids, text.split("\n\n---\n\n")):
            with st.expander(art_id):
                st.text(body[:3000])

# ---------- Page: Results ----------
elif page == "📊 Results":
    ui.hero("📊 Experiment results", "Average scores over the 30 benchmark scenarios for each configuration.",
            tag="RQ1")
    rows = result_rows()
    if not rows:
        st.info("No results yet. Run an experiment first.")
    else:
        df = pd.DataFrame(rows)
        st.dataframe(df.style.format({"Recall": "{:.0%}", "Precision": "{:.0%}", "F1": "{:.2f}"}),
                     hide_index=True, width="stretch")
        st.bar_chart(df.set_index("Run")[["Recall", "Precision", "F1"]], stack=False)
        st.caption("Recall = share of the correct articles it found. Precision = share of its answers that were correct. "
                   "F1 combines both into one balanced score (higher is better).")

# ---------- Page: Audit log ----------
elif page == "🧾 Audit log":
    ui.hero("🧾 Audit log", "Every AI action and every human decision is recorded with time and user, "
            "so the system can be checked afterwards (EU AI Act Art. 12 record-keeping, Art. 14 human oversight).",
            tag="RQ2 · Governance")
    events = read_events()
    if not events:
        st.info("Nothing logged yet.")
    else:
        df = pd.DataFrame(events)[::-1]
        kinds = st.multiselect("Show actions", sorted(df["action"].unique()), default=sorted(df["action"].unique()))
        view = df[df["action"].isin(kinds)]
        st.dataframe(view.astype(str), hide_index=True, width="stretch")
        st.download_button("⬇️ Download audit log (JSONL)", "\n".join(json.dumps(e) for e in events).encode(),
                           file_name="audit_log.jsonl")
