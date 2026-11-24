import glob, hashlib, hmac, json, os
from types import SimpleNamespace
import pandas as pd
import streamlit as st
from agents.model1_baseline import build_prompt, send, search_laws

st.set_page_config(page_title="Compliance Agent", page_icon="🛡️", layout="wide")

# ---------- Login ----------
def check_login(username, password):
    users = st.secrets.get("users", {})
    hashed = hashlib.sha256(password.encode()).hexdigest()
    return username in users and hmac.compare_digest(users[username], hashed)

if not st.session_state.get("user"):
    st.title("🛡️ Compliance Agent")
    st.caption("MSc thesis prototype · please log in")
    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Log in", type="primary"):
            if check_login(username, password):
                st.session_state.user = username
                st.rerun()
            else:
                st.error("Wrong username or password")
    st.stop()

# ---------- Sidebar ----------
st.sidebar.title("🛡️ Compliance Agent")
st.sidebar.write(f"Logged in as **{st.session_state.user}**")
page = st.sidebar.radio("Go to", ["📖 How it works", "🤖 Ask the AI", "📚 Search the laws", "📊 Results"])
if st.sidebar.button("Log out"):
    st.session_state.clear()
    st.rerun()

tasks = json.load(open("data/benchmark/tasks.json"))
examples = {f"{t['id']}: {t['scenario']}": t for t in tasks}
OWN = "(write my own)"

def score(ai_articles, correct_articles):
    ai = {a.strip().lower() for a in ai_articles}
    correct = {c.strip().lower() for c in correct_articles}
    hits = len(ai & correct)
    return hits / len(correct), (hits / len(ai) if ai else 0.0)

def saved_answer(task_id, use_rag):
    """Replay mode: the answer saved by the experiment run, if there is one."""
    path = f"results/{'rag-on' if use_rag else 'rag-off'}.json"
    if not os.path.exists(path):
        return None
    for r in json.load(open(path)):
        if r["id"] == task_id:
            return SimpleNamespace(requirements=r["ai_requirements"], articles=r["ai_articles"])
    return None

# ---------- Page: How it works ----------
if page == "📖 How it works":
    st.title("📖 How the system works")
    st.markdown("""
**The problem:** a hospital must follow GDPR, NIS2 and the EU AI Act. Turning a situation into the right security rules and law articles is slow, manual work.

**What this AI does:** you describe a situation, and it returns the security **requirements** and the **law articles** behind them.

**What happens inside, step by step:**

| Step | What happens | Thesis switch |
|---|---|---|
| 1 | You type a hospital situation | |
| 2 | *(RAG on)* The system searches the 3 laws (258 articles) for the 5 closest in meaning | **RAG** |
| 3 | A prompt is built: instructions + your situation (+ the law text if RAG is on) | |
| 4 | The prompt is sent to Gemini | |
| 5 | Gemini returns requirements and articles in a fixed format | |
| 6 | The answer is marked against the answer key: **recall** (found the right ones?) and **precision** (how many of its answers were right?) | |

**The experiment:** the same questions are asked with each switch on and off, so any change in the scores is caused by the switch alone.

**Replay mode:** answers from the experiment runs are saved. For benchmark questions the site can show the saved answer instantly instead of calling Gemini live.
""")

# ---------- Page: Ask the AI ----------
elif page == "🤖 Ask the AI":
    st.title("🤖 Ask the AI")
    choice = st.selectbox("Pick a benchmark question, or write your own", [OWN] + list(examples))
    scenario = st.text_area("Hospital scenario", value="" if choice == OWN else examples[choice]["scenario"], height=90)
    use_rag = st.toggle("📚 RAG: let the AI read the law first", value=False)

    is_benchmark = choice != OWN and scenario == examples[choice]["scenario"]
    if is_benchmark:
        mode = st.radio("Answer source", ["⚡ Saved answer from the experiment (instant)", "🌐 Live: ask Gemini now"], horizontal=True)
        live = mode.startswith("🌐")
    else:
        live = True
        st.caption("Your own question is always answered live by Gemini.")

    if st.button("Ask the AI", type="primary", disabled=not scenario.strip()):
        st.subheader("Step 1 · Build the prompt")
        prompt, found = build_prompt(scenario, use_rag)
        if use_rag:
            st.write("RAG searched the laws and found these articles:", ", ".join(found))
        else:
            st.write("RAG is off, so the AI answers from memory only.")
        with st.expander("See the exact text sent to Gemini"):
            st.text(prompt[:6000])

        st.subheader("Step 2 · Ask Gemini")
        answer = None
        if live:
            with st.spinner("Waiting for Gemini..."):
                try:
                    answer = send(prompt)
                    st.success("Live answer from Gemini")
                except Exception as e:
                    st.warning(f"Gemini did not answer live ({e}).")
        if answer is None and is_benchmark:
            answer = saved_answer(examples[choice]["id"], use_rag)
            if answer:
                st.info("⚡ Showing the answer saved during the experiment run.")
        if answer is None:
            st.error("No answer available: Gemini is busy and there is no saved answer for this question. Try again in a few minutes.")
            st.stop()

        st.subheader("Step 3 · The answer")
        expected = examples[choice]["expected_articles"] if is_benchmark else None
        left, right = st.columns(2)
        left.markdown("**Security requirements**")
        for r in answer.requirements:
            left.markdown(f"- {r}")
        right.markdown("**Law articles**")
        lower_expected = [e.lower() for e in expected] if expected else []
        for a in answer.articles:
            if not expected:
                right.markdown(f"- {a}")
            elif a.strip().lower() in lower_expected:
                right.markdown(f"- ✅ {a}")
            else:
                right.markdown(f"- ➕ {a} *(not in answer key)*")
        if expected:
            found_ai = {a.strip().lower() for a in answer.articles}
            for e in expected:
                if e.lower() not in found_ai:
                    right.markdown(f"- ❌ {e} *(missed)*")

            st.subheader("Step 4 · Marking")
            recall, precision = score(answer.articles, expected)
            c1, c2 = st.columns(2)
            c1.metric("Recall (found the right ones)", f"{recall:.0%}")
            c2.metric("Precision (answers that were right)", f"{precision:.0%}")

# ---------- Page: Search the laws ----------
elif page == "📚 Search the laws":
    st.title("📚 Search the laws")
    st.caption("This is exactly what RAG does before the AI answers.")
    query = st.text_input("What are you looking for?", "report a data breach within 72 hours")
    if query.strip():
        text, ids = search_laws(query, k=5)
        for art_id, body in zip(ids, text.split("\n\n---\n\n")):
            with st.expander(art_id):
                st.text(body[:3000])

# ---------- Page: Results ----------
elif page == "📊 Results":
    st.title("📊 Experiment results")
    rows = []
    for path in sorted(glob.glob("results/*.json")):
        data = json.load(open(path))
        recall = sum(r["recall"] for r in data) / len(data)
        precision = sum(r["precision"] for r in data) / len(data)
        f1 = 2 * recall * precision / (recall + precision) if recall + precision else 0.0
        rows.append({
            "Run": os.path.basename(path).replace(".json", ""),
            "Questions": len(data),
            "Recall": recall,
            "Precision": precision,
            "F1": f1,
        })
    if not rows:
        st.info("No results yet. Run an experiment first.")
    else:
        df = pd.DataFrame(rows)
        st.dataframe(df.style.format({"Recall": "{:.0%}", "Precision": "{:.0%}", "F1": "{:.2f}"}), hide_index=True)
        st.bar_chart(df.set_index("Run")[["Recall", "Precision", "F1"]], stack=False)
        st.caption("F1 combines recall and precision into one balanced score (higher is better).")