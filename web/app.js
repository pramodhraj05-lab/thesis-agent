// Compliance Agent frontend: plain JavaScript, no build step.
// Each page is a function that draws HTML into #page and talks to the backend at /api/...

const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (x) => `${Math.round(x * 100)}%`;

const ICONS = {
  overview: '<path d="M3 12 12 3l9 9"/><path d="M5 10v10h14V10"/>',
  mapper: '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6M8 13h8M8 17h5"/>',
  chat: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>',
  lab: '<path d="M9 3h6M10 3v6L4.5 18.5A1.7 1.7 0 0 0 6 21h12a1.7 1.7 0 0 0 1.5-2.5L14 9V3"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  results: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  rules: '<path d="M4 4h12a4 4 0 0 1 4 4v12H8a4 4 0 0 1-4-4z"/><path d="M8 9h8M8 13h8M8 17h5"/>',
  audit: '<path d="M12 2 4 5v6c0 5 3.4 9.7 8 11 4.6-1.3 8-6 8-11V5z"/><path d="m9 12 2 2 4-4"/>',
};
const SHIELD = '<svg viewBox="0 0 24 24"><path fill="#05070d" d="M12 3.5 6 5.8v5c0 4 2.6 7.6 6 8.7 3.4-1.1 6-4.7 6-8.7v-5z"/><path d="m9.3 12 1.9 1.9 3.6-3.7" stroke="#22d3ee" stroke-width="2" fill="none" stroke-linecap="round"/></svg>';
const svg = (k) => `<svg viewBox="0 0 24 24" stroke-linecap="round" stroke-linejoin="round">${ICONS[k]}</svg>`;

const PAGES = [
  { id: "overview", label: "Overview", sec: "Workspace", draw: overview },
  { id: "mapper", label: "Document mapper", draw: mapper },
  { id: "chat", label: "Ask the laws", draw: chat },
  { id: "lab", label: "Scenario lab", sec: "Research", draw: lab },
  { id: "search", label: "Law search", draw: search },
  { id: "results", label: "Results", draw: results },
  { id: "rules", label: "AI & GDPR rules", sec: "Governance", draw: rules },
  { id: "audit", label: "Audit log", draw: audit },
];

// ---------- talking to the backend ----------
async function api(path, opts = {}) {
  const init = { credentials: "same-origin", ...opts };
  if (opts.json) { init.method = init.method || "POST"; init.headers = { "Content-Type": "application/json" }; init.body = JSON.stringify(opts.json); }
  const res = await fetch(path, init);
  if (res.status === 401 && path !== "/api/login") { showLogin(); throw new Error("Please log in"); }
  const data = res.headers.get("content-type")?.includes("json") ? await res.json() : await res.text();
  if (!res.ok) throw new Error(data.detail || data || res.statusText);
  return data;
}

function toast(msg, kind = "") {
  const t = $("#toast"); t.textContent = msg; t.className = `toast show ${kind}`;
  clearTimeout(toast.t); toast.t = setTimeout(() => (t.className = "toast"), 4200);
}

function lawPill(a) {
  const l = a.toLowerCase();
  const c = l.startsWith("gdpr") ? "gdpr" : l.startsWith("nis2") ? "nis2" : l.startsWith("ai act") ? "ai" : "other";
  return `<span class="pill ${c}">${esc(a)}</span>`;
}
const pills = (list) => (list || []).map(lawPill).join("");

function busyBtn(btn, on, label) {
  btn.disabled = on;
  if (on) { btn.dataset.label = btn.innerHTML; btn.innerHTML = `<span class="spin"></span>${label || "Working..."}`; }
  else if (btn.dataset.label) btn.innerHTML = btn.dataset.label;
}

// ---------- login ----------
function showLogin() { $("#app").classList.add("hidden"); $("#login").classList.remove("hidden"); $("#lu").focus(); }

$("#login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = e.submitter; busyBtn(btn, true, "Signing in...");
  try {
    await api("/api/login", { json: { username: $("#lu").value, password: $("#lp").value } });
    $("#lp").value = ""; $("#login-err").textContent = ""; await start();
  } catch (err) { $("#login-err").textContent = err.message; }
  busyBtn(btn, false);
});

$("#logout").onclick = async () => { await api("/api/logout", { method: "POST" }); showLogin(); };
$("#menu").onclick = () => $(".side").classList.toggle("open");

async function start() {
  const me = await api("/api/me");
  $("#user-name").textContent = me.user; $("#avatar").textContent = me.user[0].toUpperCase();
  $("#model-name").textContent = `${me.model.split("/").pop()} · Groq`;
  $("#login").classList.add("hidden"); $("#app").classList.remove("hidden");
  route();
}

// ---------- navigation ----------
function drawNav(active) {
  $("#nav").innerHTML = PAGES.map((p) => `${p.sec ? `<div class="sec">${p.sec}</div>` : ""}
    <a href="#/${p.id}" class="${p.id === active ? "active" : ""}">${svg(p.id)}${p.label}</a>`).join("");
}
function route() {
  const id = location.hash.replace("#/", "") || "overview";
  const p = PAGES.find((x) => x.id === id) || PAGES[0];
  drawNav(p.id); $("#title").textContent = p.label; $("#crumb").textContent = (PAGES.slice(0, PAGES.indexOf(p) + 1).reverse().find((x) => x.sec) || {}).sec || "";
  $(".side").classList.remove("open");
  const page = $("#page"); page.style.animation = "none"; page.offsetHeight; page.style.animation = "";
  const rem = $("#remind");
  rem.classList.toggle("hidden", !["mapper", "chat", "lab", "search"].includes(p.id));
  rem.innerHTML = `⚠ AI output is a draft, not a decision. <b>Always verify</b> each article with the 🔍 Verify links to the official EUR-Lex text before relying on it. <a href="#/rules">Why?</a>`;
  p.draw(page);
}
window.addEventListener("hashchange", route);
setInterval(() => ($("#clock").textContent = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) ), 1000);

// ================= PAGES =================

// ---------- Overview ----------
async function overview(el) {
  el.innerHTML = `
  <section class="hero">
    <span class="eyebrow">// MSc applied research · Agentic AI</span>
    <h1>Map security requirements to <span class="grad-text">EU law</span>, automatically.</h1>
    <p>Upload a policy or describe a situation. The system retrieves the official GDPR, NIS2 and EU AI Act text,
       maps each requirement to the exact articles, checks the answer is grounded, and keeps a human in the loop.</p>
    <div class="actions"><a class="btn primary" href="#/mapper">Map a document →</a><a class="btn" href="#/chat">Ask the laws</a></div>
  </section>
  <div class="grid g4" id="kpis">${[1, 2, 3, 4].map(() => '<div class="glass kpi"><div class="v">…</div><div class="l">loading</div></div>').join("")}</div>
  <div class="section-title"><h3>How a request flows</h3><span>RAG → reasoning → grounding → human oversight</span></div>
  <div class="glass pipe">
    ${[["Input", "PDF, question or scenario"], ["Retrieve", "RAG over 258 articles"], ["Reason", "AI maps requirements"],
       ["Check", "grounding + scoring"], ["Review", "human approves"], ["Audit", "every step logged"]]
      .map(([b, s], i) => `<div class="node"><div class="n">0${i + 1}</div><b>${b}</b><small>${s}</small></div>`).join("")}
  </div>
  <div class="section-title"><h3>Workspace</h3><span>pick a tool</span></div>
  <div class="grid g3">
    ${[["mapper", "Document mapper", "Upload a security policy PDF. Get every requirement mapped to articles, review it, export CSV."],
       ["chat", "Ask the laws", "Plain-English answers built only from the official law text, with cited articles."],
       ["lab", "Scenario lab", "The experiment, step by step: prompt, retrieved law, answer, and score."],
       ["search", "Law search", "Run the retrieval step on its own and read the articles it finds."],
       ["results", "Results", "Recall, precision and F1 for each experiment configuration."],
       ["audit", "Audit log", "Every AI action and human decision, with time and user (AI Act Art. 12, 14)."]]
      .map(([id, t, d]) => `<div class="glass card link" onclick="location.hash='#/${id}'"><div class="ic">${svg(id)}</div><h3>${t}</h3><p>${d}</p></div>`).join("")}
  </div>`;
  try {
    const s = await api("/api/stats");
    $("#kpis").innerHTML = [[s.laws, "EU laws covered", "c"], [s.articles, "articles indexed", "v2"], [s.tasks, "benchmark scenarios", "p"], [s.best_f1.toFixed(2), "best F1 so far", "g"]]
      .map(([v, l, c]) => `<div class="glass kpi"><div class="v ${c}">${v}</div><div class="l">${l}</div></div>`).join("");
  } catch (e) { toast(e.message, "bad"); }
}

// ---------- Document mapper ----------
const doc = { info: null, rows: [], model: "", chunks: {} };

function mapper(el) {
  el.innerHTML = `
  <div class="notice">🔒 <div>Use public or synthetic documents only. Never upload confidential company or patient data.</div></div>
  <div class="grid g2">
    <div class="glass card">
      <h3>1 · Choose a document</h3><p>A security policy, requirements list or procedure, as a PDF.</p>
      <div class="drop" id="drop" style="margin-top:1rem"><div class="big-ic">📄</div><b>Drop a PDF here</b><span class="muted">or click to browse · max 20 MB</span>
        <input type="file" id="file" accept="application/pdf" hidden></div>
      <div class="row" style="margin-top:.9rem;justify-content:space-between"><span class="muted" style="font-size:.85rem">No file to hand?</span>
        <button class="btn" id="sample">Use the sample hospital policy</button></div>
    </div>
    <div class="glass card" id="docinfo"><h3>2 · Map it</h3><p>Load a document first.</p></div>
  </div>
  <div id="maprun"></div><div id="mapout"></div>`;
  const drop = $("#drop"), file = $("#file");
  drop.onclick = () => file.click();
  file.onchange = () => file.files[0] && upload(file.files[0]);
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); e.dataTransfer.files[0] && upload(e.dataTransfer.files[0]); };
  $("#sample").onclick = () => upload(null);
  if (doc.info) { showDocInfo(); if (doc.rows.length) drawMapping(); }
}

async function upload(f) {
  const fd = new FormData();
  if (f) fd.append("file", f); else fd.append("sample", "true");
  $("#docinfo").innerHTML = '<h3>2 · Map it</h3><p class="muted">Reading the PDF...</p>';
  try {
    doc.info = await api("/api/doc", { method: "POST", body: fd }); doc.rows = []; doc.chunks = {};
    $("#mapout").innerHTML = ""; $("#maprun").innerHTML = ""; showDocInfo();
  } catch (e) { $("#docinfo").innerHTML = `<h3>2 · Map it</h3><div class="notice bad">${esc(e.message)}</div>`; }
}

function showDocInfo() {
  const d = doc.info;
  $("#docinfo").innerHTML = `<h3>2 · Map it</h3>
    <p><b style="color:var(--text)">${esc(d.name)}</b></p>
    <div class="row" style="margin:.6rem 0"><span class="pill ghost">${d.chars.toLocaleString()} characters</span><span class="pill ghost">${d.parts} part${d.parts > 1 ? "s" : ""}</span>
    ${d.total_parts > d.parts ? `<span class="pill warn">first ${d.parts} of ${d.total_parts} parts (free limit)</span>` : ""}</div>
    <details><summary>Preview the text</summary><pre>${esc(d.preview)}</pre></details>
    <button class="btn primary wide" id="go" style="margin-top:1rem">Map to GDPR · NIS2 · AI Act</button>`;
  $("#go").onclick = runMapping;
}

async function runMapping() {
  const d = doc.info, btn = $("#go"); busyBtn(btn, true, "Mapping...");
  doc.rows = []; $("#mapout").innerHTML = "";
  $("#maprun").innerHTML = `<div class="glass card" style="margin-top:1rem"><div class="row" style="justify-content:space-between"><b>Mapping in progress</b><span class="muted mono" id="pstat">0 / ${d.parts}</span></div>
    <div class="progress"><i id="pbar"></i></div><div class="parts">${Array.from({ length: d.parts }, (_, i) => `<span class="part" id="part${i}">part ${i + 1}</span>`).join("")}</div>
    <p class="muted" style="font-size:.82rem;margin:.7rem 0 0">Each part: retrieve the 4 closest articles → AI maps the requirements → grounding check. If a model is busy, the next one takes over.</p></div>`;
  let failed = 0;
  for (let i = 0; i < d.parts; i++) {
    $(`#part${i}`).className = "part run";
    try {
      const r = await api(`/api/doc/${d.id}/part/${i}`, { method: "POST" });
      r.rows.forEach((x) => (x.Decision = "Pending")); doc.rows.push(...r.rows); doc.model = r.model; doc.chunks[i] = r.chunk;
      $(`#part${i}`).className = "part done";
    } catch (e) { failed++; $(`#part${i}`).className = "part fail"; toast(e.message, "bad"); if (e.message.includes("upload")) break; }
    $("#pbar").style.width = pct((i + 1) / d.parts); $("#pstat").textContent = `${i + 1} / ${d.parts}`;
    if (doc.rows.length) drawMapping();
  }
  busyBtn(btn, false);
  if (!doc.rows.length) $("#mapout").innerHTML = `<div class="notice ${failed ? "bad" : "info"}" style="margin-top:1rem">${failed ? "The AI models were busy, so nothing was mapped. Try again in a few minutes." : "No security requirements were found in this document."}</div>`;
  else toast(`Mapped ${doc.rows.length} requirements${failed ? ` (${failed} part(s) failed)` : ""}`, failed ? "bad" : "ok");
}

function articleList(rows) { return rows.flatMap((r) => r.Articles.split(",").map((a) => a.trim()).filter(Boolean)); }

function drawMapping() {
  const rows = doc.rows, arts = articleList(rows), grounded = rows.filter((r) => r.Grounded).length / rows.length;
  const law = { GDPR: 0, NIS2: 0, "AI Act": 0 };
  arts.forEach((a) => Object.keys(law).forEach((k) => a.toLowerCase().startsWith(k.toLowerCase()) && law[k]++));
  const max = Math.max(1, ...Object.values(law));
  $("#mapout").innerHTML = `
  <div class="section-title"><h3>Results</h3><span>answered by ${esc(doc.model.split("/").pop())}</span></div>
  <div class="grid g4">
    <div class="glass kpi"><div class="v c">${rows.length}</div><div class="l">requirements found</div></div>
    <div class="glass kpi"><div class="v v2">${new Set(arts).size}</div><div class="l">distinct articles cited</div></div>
    <div class="glass kpi"><div class="v g">${pct(grounded)}</div><div class="l">grounded in retrieved law</div></div>
    <div class="glass kpi"><div class="v p" id="reviewed">0 / ${rows.length}</div><div class="l">human-reviewed</div></div>
  </div>
  <div class="section-title"><h3>Human review</h3><span>approve, reject or edit each mapping</span></div>
  <div class="table-wrap"><table><thead><tr><th>Decision</th><th>Requirement</th><th>Articles</th><th>Reason</th><th>Checks</th></tr></thead><tbody>
  ${rows.map((r, i) => `<tr>
    <td><select data-i="${i}" class="dec dec-${r.Decision}">${["Pending", "Approved", "Rejected", "Edited"].map((o) => `<option ${o === r.Decision ? "selected" : ""}>${o}</option>`).join("")}</select>
      <button class="btn verify" data-i="${i}">🔍 Verify</button>
      ${r.Feedback || r.Note ? `<div class="rownote" title="${esc(r.Note)}">💬 ${esc(r.Feedback || "note")}${r.Note ? `: ${esc(r.Note.slice(0, 60))}${r.Note.length > 60 ? "…" : ""}` : ""}</div>` : ""}</td>
    <td class="req">${esc(r.Requirement)}</td>
    <td><div>${pills(r.Articles.split(",").map((a) => a.trim()).filter(Boolean))}</div><input data-i="${i}" class="arts" value="${esc(r.Articles)}" title="Edit the articles"></td>
    <td class="why">${esc(r.Reason)}</td>
    <td>${r.QuoteFound ? '<span class="pill ok" title="The quoted sentence is really in your document">✓ in document</span>' : '<span class="pill warn" title="The AI quote was not found word for word in your document">check doc</span>'}
      ${r.Grounded ? '<span class="pill ok" title="Every cited article was in the law text the AI was given">✓ grounded</span>' : '<span class="pill warn" title="At least one article was not in the retrieved law text">check law</span>'}</td></tr>`).join("")}
  </tbody></table></div>
  <div class="row" style="margin-top:1rem;justify-content:flex-end"><button class="btn" id="csv">⬇ Download CSV</button><button class="btn primary" id="save">Save review to audit log</button></div>
  <div class="grid g2" style="margin-top:1rem"><div class="glass"><div class="section-title" style="margin:1.2rem 1.3rem 0"><h3>Citations by law</h3></div>
    <div class="bars">${Object.entries(law).map(([k, v]) => `<div class="bar-row"><span>${lawPill(k)}</span><div class="track"><i style="width:${(v / max) * 100}%;background:${k === "GDPR" ? "#38bdf8" : k === "NIS2" ? "#34d399" : "#f472b6"}"></i></div><span class="mono">${v}</span></div>`).join("")}</div></div>
    <div class="glass card"><h3>Why the human check matters</h3><p>The EU AI Act (Art. 14) expects people to oversee AI systems. Here a person approves or corrects every mapping, and the decision is written to the audit log with their name and the time. “Grounded” shows whether each cited article was in the law text the AI was actually given.</p></div></div>`;
  const reviewed = () => ($("#reviewed").textContent = `${rows.filter((r) => r.Decision !== "Pending").length} / ${rows.length}`);
  reviewed();
  document.querySelectorAll("select.dec").forEach((s) => (s.onchange = () => { rows[s.dataset.i].Decision = s.value; s.className = `dec dec-${s.value}`; reviewed(); }));
  document.querySelectorAll("input.arts").forEach((inp) => (inp.onchange = () => {
    const r = rows[inp.dataset.i]; r.Articles = inp.value; if (r.Decision === "Pending") r.Decision = "Edited"; drawMapping(); }));
  document.querySelectorAll("button.verify").forEach((b) => (b.onclick = () => openVerify(+b.dataset.i)));
  $("#csv").onclick = () => {
    const cols = ["Decision", "Feedback", "Note", "Requirement", "Quote", "Articles", "Reason", "QuoteFound", "Grounded"];
    const csv = [cols.join(","), ...rows.map((r) => cols.map((c) => `"${String(r[c] ?? "").replace(/"/g, '""')}"`).join(","))].join("\n");
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" })); a.download = "compliance_mapping.csv"; a.click();
  };
  $("#save").onclick = async () => {
    try { const r = await api("/api/review", { json: { file: doc.info.name, rows } }); toast(`Review saved: ${Object.entries(r.decisions).map(([k, v]) => `${v} ${k}`).join(", ")}`, "ok"); }
    catch (e) { toast(e.message, "bad"); }
  };
}

// ---------- Verify panel: document sentence + official law side by side ----------
const lawCache = {};
async function getArticle(ref) {
  if (!lawCache[ref]) lawCache[ref] = api(`/api/article?ref=${encodeURIComponent(ref)}`).catch((e) => ({ error: e.message, id: ref }));
  return lawCache[ref];
}
function highlight(chunk, quote) {
  const text = (chunk || "").replace(/\s+/g, " ").trim(), q = (quote || "").replace(/\s+/g, " ").trim();
  const at = q ? text.toLowerCase().indexOf(q.toLowerCase()) : -1;
  if (at < 0) return esc(text);
  return esc(text.slice(0, at)) + `<mark>${esc(text.slice(at, at + q.length))}</mark>` + esc(text.slice(at + q.length));
}
async function openVerify(i) {
  const rows = doc.rows, r = rows[i];
  let host = $("#drawer");
  if (!host) { host = document.createElement("div"); host.id = "drawer"; document.body.appendChild(host); }
  const refs = r.Articles.split(",").map((a) => a.trim()).filter(Boolean);
  host.innerHTML = `<div class="drawer-bg"></div><aside class="drawer">
    <header class="dh"><div><div class="crumb">Verify row ${i + 1} of ${rows.length}</div><h3>${esc(r.Requirement)}</h3></div><button class="icon-btn" id="dclose">✕</button></header>
    <div class="dbody">
      <section><div class="dt"><span class="step-n">1</span>From your document <span class="muted">· ${esc(doc.info.name)}</span>
        ${r.QuoteFound ? '<span class="pill ok">✓ sentence found in document</span>' : '<span class="pill warn">⚠ quote not found word for word</span>'}</div>
        <div class="quote">“${esc(r.Quote || "(the AI gave no quote)")}”</div>
        <details ${r.QuoteFound ? "" : "open"}><summary>Show it in context</summary><div class="context">${highlight(doc.chunks[r.Part], r.Quote)}</div></details>
        <p class="ask">❓ Does your document really ask for this?</p></section>
      <section><div class="dt"><span class="step-n">2</span>From the official law <span class="muted">· EUR-Lex text</span></div>
        <div id="arts">${refs.length ? refs.map((a) => `<div class="art glass"><div class="muted">Loading ${esc(a)}...</div></div>`).join("") : '<div class="notice">No article was cited.</div>'}</div>
        <div class="ai-why"><b>AI's reason:</b> ${esc(r.Reason)}</div>
        <p class="ask">❓ Does this article really require it?</p></section>
    </div>
    <footer class="df">
      <label>Articles (edit if wrong)<input id="darts" value="${esc(r.Articles)}"></label>
      <div class="grid g2 fbgrid"><label><span>Feedback reason <span class="muted">· needed to reject or edit</span></span><select id="dreason">${reasonOptions(ROW_REASONS, r.Feedback)}</select></label>
        <label><span>Your note for the team <span class="muted">· optional</span></span><textarea id="dnote" placeholder="e.g. Remote access is covered by NIS2 Art. 21(2)(j), not GDPR Art. 32">${esc(r.Note || "")}</textarea></label></div>
      <div class="row" style="justify-content:space-between;margin-top:.8rem">
        <div class="row" style="gap:.4rem"><button class="btn" id="dprev" ${i === 0 ? "disabled" : ""}>←</button><button class="btn" id="dnext" ${i === rows.length - 1 ? "disabled" : ""}>→</button></div>
        <div class="row" style="gap:.5rem"><button class="btn bad" data-d="Rejected">✕ Reject</button><button class="btn warnb" data-d="Edited">✎ Save edit</button><button class="btn primary" data-d="Approved">✓ Approve</button></div>
      </div><p class="muted" style="font-size:.78rem;margin:.6rem 0 0">Current decision: <b>${esc(r.Decision)}</b> · each decision is written to the audit log with your name and the time.</p>
    </footer></aside>`;
  const close = () => { host.innerHTML = ""; drawMapping(); };
  $("#dclose").onclick = close; host.querySelector(".drawer-bg").onclick = close;
  $("#dprev").onclick = () => openVerify(i - 1); $("#dnext").onclick = () => openVerify(i + 1);
  host.querySelectorAll("[data-d]").forEach((b) => (b.onclick = async () => {
    const reason = $("#dreason").value, note = $("#dnote").value.trim();
    if (b.dataset.d !== "Approved" && !reason) return toast("Pick a feedback reason to reject or edit", "bad");
    r.Articles = $("#darts").value; r.Decision = b.dataset.d; r.Feedback = reason; r.Note = note;
    try { await api("/api/verify", { json: { file: doc.info.name, requirement: r.Requirement, decision: r.Decision, articles: r.Articles, reason, note } }); toast(`Row ${i + 1}: ${r.Decision}`, "ok"); }
    catch (e) { toast(e.message, "bad"); }
    i < rows.length - 1 ? openVerify(i + 1) : close();
  }));
  const arts = await Promise.all(refs.map(getArticle));
  if (!$("#arts")) return;
  $("#arts").innerHTML = arts.map((a) => a.error ? `<div class="art glass"><div class="row">${lawPill(a.id)}<span class="pill bad">not found in the official text</span></div><p class="muted" style="font-size:.85rem">${esc(a.error)}. This article may not exist: consider rejecting or editing.</p></div>`
    : `<div class="art glass"><div class="row" style="justify-content:space-between"><div>${lawPill(a.id)}<span class="muted" style="font-size:.8rem">${esc(a.title)} · page ${a.page}</span></div>
       <div class="row" style="gap:.4rem"><a class="btn sm" href="${a.pdf}" target="_blank">📄 Official PDF · p. ${a.page}</a><a class="btn sm" href="${a.eurlex}" target="_blank">EUR-Lex ↗</a></div></div>
       <pre>${esc(a.text)}</pre></div>`).join("");
}

// ---------- Feedback on AI answers (more than approve / reject) ----------
const ANSWER_REASONS = ["Wrong article", "Missing article", "Article does not require this", "Too generic to act on", "Explanation unclear or wrong", "Other"];
const ROW_REASONS = ["Wrong article", "Missing article", "Requirement is not in the document", "Article does not require this", "Too generic to act on", "Other"];
const reasonOptions = (list, cur = "") => `<option value="">Choose a reason...</option>` + list.map((o) => `<option ${o === cur ? "selected" : ""}>${o}</option>`).join("");
function feedbackHtml(fb) {
  if (fb && fb.sent) return `<div class="fb sent">${fb.helpful ? "👍 Marked helpful" : `👎 ${esc(fb.reason)}`}${fb.note ? ` · “${esc(fb.note)}”` : ""} <span class="muted">· saved to the audit log</span></div>`;
  return `<div class="fb"><span class="muted">Was this useful?</span><button class="btn sm fb-yes">👍 Yes</button><button class="btn sm fb-no">👎 No</button>
    <div class="fb-form hidden"><select class="fb-reason">${reasonOptions(ANSWER_REASONS)}</select>
      <textarea class="fb-note" placeholder="Explain for the team, e.g. 'Should be GDPR Art. 35: health data app needs a DPIA'"></textarea>
      <button class="btn sm primary fb-send">Send feedback</button></div></div>`;
}
function wireFeedback(box, state, payload, redraw) {
  if (!box || state.sent) return;
  const send = async (helpful) => {
    const reason = helpful ? "" : $(".fb-reason", box).value, note = helpful ? "" : $(".fb-note", box).value.trim();
    if (!helpful && !reason) return toast("Pick a reason so the team knows what went wrong", "bad");
    try { await api("/api/feedback", { json: { ...payload(), helpful, reason, note } }); Object.assign(state, { sent: true, helpful, reason, note }); toast("Thanks, feedback saved to the audit log", "ok"); redraw(); }
    catch (e) { toast(e.message, "bad"); }
  };
  $(".fb-yes", box).onclick = () => send(true);
  $(".fb-no", box).onclick = () => $(".fb-form", box).classList.remove("hidden");
  $(".fb-send", box).onclick = () => send(false);
}

// ---------- Ask the laws (chat) ----------
const chatState = [];
function chat(el) {
  el.innerHTML = `<div class="glass chat"><div class="msgs" id="msgs"></div>
    <form class="composer" id="composer"><input id="q" placeholder="Ask about GDPR, NIS2 or the EU AI Act..." autocomplete="off"><button class="btn primary" id="send">Send</button></form></div>
    <p class="muted" style="font-size:.8rem;margin-top:.6rem">Research prototype, not legal advice. Answers use only the retrieved law text.</p>`;
  drawMsgs();
  $("#composer").onsubmit = (e) => { e.preventDefault(); const q = $("#q").value.trim(); if (q) ask(q); };
}
function drawMsgs(typing = false) {
  const m = $("#msgs"); if (!m) return;
  if (!chatState.length && !typing) {
    m.innerHTML = `<div class="empty"><span class="shield">${SHIELD}</span><h3>Ask the laws anything</h3><p>Answers are built from the official text of GDPR, NIS2 and the EU AI Act, with the articles cited.</p>
      <div class="chips">${["How fast must a hospital report a data breach?", "Does an AI triage tool need human oversight?", "What security measures does NIS2 require?", "When is a DPIA required?"]
        .map((s) => `<button class="chip">${s}</button>`).join("")}</div></div>`;
    m.querySelectorAll(".chip").forEach((c) => (c.onclick = () => ask(c.textContent)));
    return;
  }
  m.innerHTML = chatState.map((x) => x.role === "user" ? `<div class="msg user">${esc(x.text)}</div>`
    : `<div class="msg bot ${x.err ? "err" : ""}">${esc(x.text).replace(/\n/g, "<br>")}${x.cites?.length ? `<div style="margin-top:.7rem">${pills(x.cites)}</div>` : ""}
       ${x.model ? `<div class="meta">retrieved: ${esc((x.retrieved || []).join(", "))} · ${esc(x.model.split("/").pop())}</div>` : ""}
       ${x.model ? `<div class="fbhost" data-i="${chatState.indexOf(x)}">${feedbackHtml(x.fb)}</div>` : ""}</div>`).join("")
    + (typing ? '<div class="msg bot typing"><span></span><span></span><span></span></div>' : "");
  m.querySelectorAll(".fbhost").forEach((h) => {
    const i = +h.dataset.i, x = chatState[i]; x.fb = x.fb || {};
    const q = chatState.slice(0, i).reverse().find((y) => y.role === "user");
    wireFeedback(h, x.fb, () => ({ where: "chat", question: q ? q.text : "", answer: x.text, articles: x.cites || [] }), () => { const top = m.scrollTop; drawMsgs(); m.scrollTop = top; });
  });
  m.scrollTop = m.scrollHeight;
}
async function ask(q) {
  const history = chatState.filter((x) => !x.err).map((x) => [x.role, x.text]);
  chatState.push({ role: "user", text: q }); $("#q").value = ""; busyBtn($("#send"), true, ""); drawMsgs(true);
  try { const r = await api("/api/chat", { json: { question: q, history } }); chatState.push({ role: "assistant", text: r.answer, cites: r.citations, retrieved: r.retrieved, model: r.model }); }
  catch (e) { chatState.push({ role: "assistant", text: e.message, err: true }); }
  if ($("#send")) busyBtn($("#send"), false); drawMsgs();
}

// ---------- Scenario lab ----------
let TASKS = null;
async function lab(el) {
  el.innerHTML = `<div class="glass card">
    <label>Benchmark scenario<select id="task"><option value="">(write my own)</option></select></label>
    <label style="margin-top:.9rem">Hospital scenario<textarea id="scen" placeholder="Describe a situation, e.g. doctors log in from home to view patient records"></textarea></label>
    <div class="row" style="margin-top:1rem;justify-content:space-between">
      <div class="row"><label class="switch"><input type="checkbox" id="rag"><span class="t"></span>RAG</label>
        <label class="switch"><input type="checkbox" id="mcp"><span class="t"></span>MCP tools</label>
        <label class="switch"><input type="checkbox" id="multi"><span class="t"></span>Multi-agent</label>
        <div class="seg" id="seg"><button class="on" data-v="saved">⚡ Saved answer</button><button data-v="live">🌐 Live</button></div></div>
      <button class="btn primary" id="run">Run scenario</button></div></div>
    <div id="labout"></div>`;
  TASKS = TASKS || await api("/api/tasks").catch(() => []);
  $("#task").innerHTML += TASKS.map((t) => `<option value="${t.id}">${t.id} · ${esc(t.scenario.slice(0, 90))}${t.scenario.length > 90 ? "…" : ""}</option>`).join("");
  let live = false;
  const seg = $("#seg");
  const setSeg = () => { const own = !$("#task").value; seg.style.display = own ? "none" : ""; };
  seg.querySelectorAll("button").forEach((b) => (b.onclick = () => { seg.querySelectorAll("button").forEach((x) => x.classList.remove("on")); b.classList.add("on"); live = b.dataset.v === "live"; }));
  $("#task").onchange = () => { const t = TASKS.find((x) => x.id === $("#task").value); $("#scen").value = t ? t.scenario : ""; setSeg(); };
  setSeg();
  $("#run").onclick = async () => {
    const scenario = $("#scen").value.trim(); if (!scenario) return toast("Write or pick a scenario first", "bad");
    const btn = $("#run"); busyBtn(btn, true, "Running...");
    try {
      const r = await api("/api/scenario", { json: { scenario, rag: $("#rag").checked, mcp: $("#mcp").checked, multi: $("#multi").checked,
        live: live || !$("#task").value, task_id: $("#task").value || null } });
      drawLab(r, $("#rag").checked);
    } catch (e) { $("#labout").innerHTML = `<div class="notice bad" style="margin-top:1rem">${esc(e.message)}</div>`; }
    busyBtn(btn, false);
  };
}
function drawLab(r, rag) {
  const marks = r.marks ? r.marks.map((m) => `<span class="pill ${m.ok ? "ok" : "warn"}">${m.ok ? "✓" : "+"} ${esc(m.article)}</span>`).join("")
    + r.missed.map((m) => `<span class="pill bad">✗ ${esc(m)}</span>`).join("") : pills(r.articles);
  $("#labout").innerHTML = `<div class="steps">
    <div class="step"><div class="num">1</div><div class="glass card"><h3>Build the prompt</h3>
      <p>${rag ? `RAG searched 258 articles and put these in the prompt:</p><div style="margin-top:.5rem">${pills(r.retrieved)}</div>` : "RAG is off, so no law text is added to the prompt.</p>"}
      <p style="margin-top:.6rem">${r.config.includes("mcp1") ? "MCP is on: the agent looks up the official law text itself with its tools (see step 2)." : r.config.includes("multi1") || rag ? "MCP is off: the agent has no tools." : "MCP is off too, so the AI answers from its own memory only."}</p>
      <details><summary>See the exact text sent to the AI</summary><pre>${esc(r.prompt)}</pre></details></div></div>
    <div class="step"><div class="num">2</div><div class="glass card"><h3>The agents at work</h3>
      <p><span class="pill ghost mono">${esc(r.config)}</span><span class="pill ghost">${esc(r.source)}</span>
      ${r.cost && r.cost.calls ? `<span class="pill ghost">${r.cost.calls} model calls</span><span class="pill ghost">${r.cost.tool_calls} tool calls</span><span class="pill ghost">${(r.cost.tokens_in + r.cost.tokens_out).toLocaleString()} tokens</span><span class="pill ghost">${r.cost.seconds}s</span>` : ""}</p>
      ${r.trace && r.trace.length ? traceHtml(r) : '<p style="margin-top:.5rem">One agent, one call: no extra steps.</p>'}</div></div>
    <div class="step"><div class="num">3</div><div class="glass card"><h3>The answer</h3><div class="grid g2" style="margin-top:.6rem">
      <div><p><b style="color:var(--text)">Security requirements</b></p><ul class="clean">${r.requirements.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>
      <div><p><b style="color:var(--text)">Law articles</b></p><div style="margin-top:.5rem">${marks}</div>
      ${r.marks ? '<p style="font-size:.78rem;margin-top:.5rem">✓ in answer key · + extra · ✗ missed</p>' : ""}</div></div>
      ${sourcesHtml(r)}</div></div>
    ${r.expected ? `<div class="step"><div class="num">4</div><div class="glass card"><h3>Marking against the answer key</h3>
      <div style="margin-top:.6rem;padding:.8rem 1rem;border:1px solid var(--line);border-radius:12px;background:rgba(2,6,14,.4)"><p><b style="color:var(--text)">The answer key</b> <span class="muted">· fixed before testing (data/benchmark/tasks.json) · rule: an article counts only if its text directly requires the measure</span></p>
      ${r.expected.map((e) => { const got = (r.marks || []).some((m) => m.ok && m.article.replace(/[\s.]/g, "").toLowerCase() === e.replace(/[\s.]/g, "").toLowerCase());
        return `<div style="display:flex;flex-wrap:wrap;align-items:center;gap:.4rem;margin-top:.5rem">${lawPill(e)}${got ? '<span class="pill ok">✓ found</span>' : '<span class="pill bad">✗ missed</span>'}<span class="muted">${esc((r.key_reasons || {})[e] || "")}</span></div>`; }).join("")}
      ${(r.key_requirements || []).length ? `<p class="muted" style="margin-top:.6rem;font-size:.85rem">Expected requirements: ${r.key_requirements.map(esc).join(" · ")}</p>` : ""}</div>
      <div class="score" style="margin-top:.7rem">
      <div class="glass kpi"><div class="v c">${pct(r.recall)}</div><div class="l">Recall: share of the correct articles found</div></div>
      <div class="glass kpi"><div class="v v2">${pct(r.precision)}</div><div class="l">Precision: share of its answers that were correct</div></div>
      <div class="glass kpi"><div class="v g">${(r.recall + r.precision ? 2 * r.recall * r.precision / (r.recall + r.precision) : 0).toFixed(2)}</div><div class="l">F1 = 2 × P × R ÷ (P + R)</div></div></div></div></div>` : ""}
    ${verifyStep(r, r.expected ? 5 : 4)}
    <div class="step"><div class="num">${(r.expected ? 5 : 4) + ((r.sources || []).length ? 1 : 0)}</div><div class="glass card"><h3>Your feedback</h3>
      <p>Approve / reject is not enough: if the answer is not useful, say why, so the team can see where the agent goes wrong.</p>
      <div id="labfb">${feedbackHtml(r.fb)}</div></div></div>
  </div>`;
  document.querySelectorAll("button.src-verify").forEach((b) => (b.onclick = () => openSource(r, +b.dataset.i)));
  r.fb = r.fb || {};
  wireFeedback($("#labfb"), r.fb, () => ({ where: "scenario", question: $("#scen") ? $("#scen").value : "", answer: r.requirements.join("; "), articles: r.articles, config: r.config }),
    () => ($("#labfb").innerHTML = feedbackHtml(r.fb)));
}

// Evidence: each MCP tool call with what the server returned, and where each answer article came from
function traceHtml(r) {
  let k = 0;
  const ev = r.evidence || [];
  return `<ol class="trace">${r.trace.map((t) => {
    if (!t.startsWith("MCP: ") || t.startsWith("MCP: discovered")) return `<li>${esc(t)}</li>`;
    const e = ev[k++];
    if (!e) return `<li>${esc(t)}</li>`;
    const call = `${esc(e.tool)}(${esc(Object.values(e.args || {}).join(", "))})`;
    if (!e.ok) return `<li><span class="pill warn">⚠ ${call}</span> <span class="muted">${esc(e.note)}</span></li>`;
    const what = e.tool === "get_article" ? `returned the official text of ${esc(e.id)} · PDF page ${e.page}` : `returned ${esc(e.note)}`;
    const links = e.pdf ? `<div class="row" style="gap:.4rem;margin:.5rem 0"><a class="btn sm" href="${e.pdf}" target="_blank">📄 Official PDF · p. ${e.page}</a><a class="btn sm" href="${e.eurlex}" target="_blank">EUR-Lex ↗</a></div>` : "";
    return `<li><details class="ev"><summary><span class="pill ok">✓ ${call}</span> <span class="muted">${what}</span></summary>${links}<pre>${esc(e.text)}</pre></details></li>`;
  }).join("")}</ol>
  ${ev.length ? '<p class="muted" style="font-size:.78rem;margin-top:.4rem">Click a tool call to see what the MCP server returned. The server only reads the official EUR-Lex files, so this is the exact text the agent received.</p>' : ""}`;
}
function sourcesHtml(r) {
  const src = r.sources || [];
  if (!src.length) return "";
  const verified = src.filter((s) => s.read_mcp || s.in_rag).length;
  const row = (s) => {
    const tags = [];
    if (!s.exists) tags.push('<span class="pill bad">✗ does not exist in the official text</span>');
    if (s.read_mcp) tags.push('<span class="pill ok">📖 read via MCP</span>');
    if (s.in_rag) tags.push('<span class="pill ok">📚 given by RAG</span>');
    if (s.exists && !s.read_mcp && !s.in_rag) tags.push('<span class="pill warn">⚠ not read in this run (model memory)</span>');
    return `<div class="src-row">${lawPill(s.article)}${tags.join("")}</div>`;
  };
  return `<div class="src-box"><p><b style="color:var(--text)">Where each article came from</b> <span class="muted">· ${verified} of ${src.length} cited articles were read from the official text in this run</span></p>${src.map(row).join("")}</div>`;
}

// Step 5: verify every article at its official source
function howFound(r, s) {
  const multi = r.config.includes("multi1") ? "Agent 2 (compliance) " : "The agent ";
  if (!s.exists) return { tag: '<span class="pill bad">✗ does not exist</span>', text: "This article is not in the official text: the AI invented it." };
  const parts = [];
  if (s.read_mcp) parts.push(`${multi}opened it with MCP tool call ${s.mcp_call}: get_article("${esc(s.article)}"). The MCP server returned the official text shown below.`);
  if (s.in_rag) parts.push(`RAG put it in the prompt as result ${s.rag_rank} of ${s.rag_total}, found by meaning search over 258 articles. The agent received the first 1,500 characters.`);
  if (!parts.length) parts.push("It was not read in this run: no tool call opened it and RAG did not give it. The AI cited it from its own memory, so check it carefully against the official text.");
  const tag = s.read_mcp ? '<span class="pill ok">📖 MCP</span>' : s.in_rag ? '<span class="pill ok">📚 RAG</span>' : '<span class="pill warn">⚠ memory</span>';
  return { tag: tag + (s.read_mcp && s.in_rag ? '<span class="pill ok">📚 RAG</span>' : ""), text: parts.join(" ") };
}
function verifyStep(r, n) {
  const src = r.sources || [];
  if (!src.length) return "";
  const keyed = new Set((r.marks || []).filter((m) => m.ok).map((m) => m.article));
  return `<div class="step"><div class="num">${n}</div><div class="glass card"><h3>Verify the sources</h3>
    <p>Open each article at its official source: how the agent got it, the exact text it received, and the EUR-Lex PDF at the right page.</p>
    <div class="vlist">${src.map((s, i) => `<div class="vrow">${lawPill(s.article)}${howFound(r, s).tag}
      ${r.marks ? (keyed.has(s.article) ? '<span class="pill ok">✓ in answer key</span>' : '<span class="pill ghost">+ extra</span>') : ""}
      <button class="btn sm src-verify" data-i="${i}">🔍 Verify</button></div>`).join("")}</div></div></div>`;
}
async function openSource(r, i) {
  const s = r.sources[i];
  let host = $("#drawer");
  if (!host) { host = document.createElement("div"); host.id = "drawer"; document.body.appendChild(host); }
  const how = howFound(r, s);
  host.innerHTML = `<div class="drawer-bg"></div><aside class="drawer wide">
    <header class="dh"><div><div class="crumb">Verify source ${i + 1} of ${r.sources.length}</div><h3>${esc(s.article)}</h3></div><button class="icon-btn" id="dclose">✕</button></header>
    <div class="vsplit">
      <div class="dbody">
        <section><div class="dt"><span class="step-n">1</span>How the agent got it ${how.tag}</div><p>${how.text}</p></section>
        <section><div class="dt"><span class="step-n">2</span>The official text</div><div id="vtext"><p class="muted">Loading...</p></div></section>
        <p class="ask">❓ Does this article really require what the scenario needs?</p>
      </div>
      <div class="vpdf" id="vpdf"><p class="muted" style="padding:1rem">Loading the official PDF...</p></div>
    </div>
    <footer class="df row" style="justify-content:space-between">
      <button class="btn" id="vprev" ${i === 0 ? "disabled" : ""}>← Previous</button>
      <button class="btn" id="vnext" ${i === r.sources.length - 1 ? "disabled" : ""}>Next →</button>
    </footer></aside>`;
  const close = () => (host.innerHTML = "");
  $("#dclose").onclick = close; host.querySelector(".drawer-bg").onclick = close;
  $("#vprev").onclick = () => openSource(r, i - 1); $("#vnext").onclick = () => openSource(r, i + 1);
  if (!s.exists) { $("#vtext").innerHTML = '<div class="notice bad">Not found in the official GDPR, NIS2 or AI Act text.</div>'; $("#vpdf").innerHTML = ""; return; }
  const a = await getArticle(s.article);
  if (a.error) { $("#vtext").innerHTML = `<div class="notice bad">${esc(a.error)}</div>`; return; }
  const shown = s.read_mcp ? a.text.slice(0, 3000) : s.in_rag ? a.text.slice(0, 1500) : a.text;
  const label = s.read_mcp ? "Exactly what the MCP tool returned to the agent" : s.in_rag ? "What RAG put in the prompt (first 1,500 characters)" : "The full official article (the agent did not read it)";
  $("#vtext").innerHTML = `<p class="muted" style="font-size:.82rem">${label} · ${esc(a.title)} · PDF page ${a.page}</p><pre>${esc(shown)}</pre>
    <div class="row" style="gap:.4rem;margin-top:.6rem"><a class="btn sm" href="${a.pdf}" target="_blank">📄 Open PDF in a new tab</a><a class="btn sm" href="${a.eurlex}" target="_blank">EUR-Lex ↗</a></div>`;
  $("#vpdf").innerHTML = `<iframe src="${a.pdf}" title="Official PDF of ${esc(a.title)}, page ${a.page}"></iframe>`;
}

// ---------- Law search ----------
function search(el) {
  el.innerHTML = `<div class="glass card"><form class="row" id="sf"><input id="sq" value="report a data breach within 72 hours" style="flex:1"><button class="btn primary">Search</button></form>
    <p style="margin-top:.7rem;font-size:.85rem">This is exactly what RAG does before the AI answers: find the 5 articles closest in meaning to your words, out of 258.</p></div><div id="sout" style="margin-top:1rem"></div>`;
  const go = async (e) => {
    e && e.preventDefault(); $("#sout").innerHTML = '<p class="muted">Searching...</p>';
    try {
      const hits = await api(`/api/search?q=${encodeURIComponent($("#sq").value)}`);
      $("#sout").innerHTML = hits.map((h, i) => `<details class="acc" ${i === 0 ? "open" : ""}><summary><span class="rank">#${i + 1}</span>${lawPill(h.id)}</summary><pre>${esc(h.text)}</pre></details>`).join("");
    } catch (er) { $("#sout").innerHTML = `<div class="notice bad">${esc(er.message)}</div>`; }
  };
  $("#sf").onsubmit = go; go();
}

// ---------- Results ----------
function barChart(rows) {
  const colors = { recall: "#22d3ee", precision: "#a78bfa", f1: "#34d399" };
  const W = Math.max(760, rows.length * 120), H = 300, pad = 40, gw = (W - pad * 2) / rows.length, bw = Math.min(40, gw / 4.5);
  const bars = rows.map((r, i) => ["recall", "precision", "f1"].map((k, j) => {
    const x = pad + i * gw + gw / 2 - bw * 1.5 + j * bw, h = r[k] * (H - pad * 2), y = H - pad - h;
    return `<rect x="${x + 2}" y="${y}" width="${bw - 4}" height="${h}" rx="4" fill="${colors[k]}" opacity=".9"><title>${r.run} ${k}: ${k === "f1" ? r[k].toFixed(2) : pct(r[k])}</title></rect>`;
  }).join("") + `<text x="${pad + i * gw + gw / 2}" y="${H - pad + 20}" text-anchor="middle" fill="#e6edf7" font-size="11" font-family="JetBrains Mono">${esc(r.run.replace(/_/g, " "))}</text>`).join("");
  const grid = [0, .25, .5, .75, 1].map((v) => { const y = H - pad - v * (H - pad * 2); return `<line x1="${pad}" x2="${W - pad}" y1="${y}" y2="${y}" stroke="rgba(148,163,184,.12)"/><text x="${pad - 8}" y="${y + 4}" text-anchor="end" fill="#5b6779" font-size="10" font-family="JetBrains Mono">${v * 100}%</text>`; }).join("");
  return `<div class="glass chart" style="margin-top:1rem;overflow-x:auto"><svg viewBox="0 0 ${W} ${H}" style="min-width:${Math.min(W, 900)}px">${grid}${bars}</svg>
    <div class="legend" style="padding:0">${Object.entries(colors).map(([k, c]) => `<span><i style="background:${c}"></i>${k === "f1" ? "F1" : k[0].toUpperCase() + k.slice(1)}</span>`).join("")}</div></div>`;
}
async function results(el) {
  el.innerHTML = '<p class="muted">Loading...</p>';
  const data = await api("/api/results").catch((e) => (toast(e.message, "bad"), { pilot: [], full: [], report: "" }));
  const onoff = (v) => v ? '<span class="pill ok">on</span>' : '<span class="pill ghost">off</span>';
  const best = data.full.length ? Math.max(...data.full.map((r) => r.f1)) : 0;
  el.innerHTML = `
  <div class="section-title" style="margin-top:0"><h3>Full experiment · 8 configurations</h3><span>RAG × MCP × Multi-agent · mean over tasks and repeats</span></div>
  ${data.full.length ? `<div class="table-wrap"><table><thead><tr><th>Config</th><th>RAG</th><th>MCP</th><th>Multi</th><th>Runs</th><th>Recall</th><th>Precision</th><th>F1</th><th>Avg time</th><th>Avg tokens</th></tr></thead><tbody>
    ${data.full.map((r) => `<tr><td class="mono">${esc(r.run)}</td><td>${onoff(r.rag)}</td><td>${onoff(r.mcp)}</td><td>${onoff(r.multi)}</td><td>${r.questions} <span class="muted">(${r.reps} rep)</span></td>
      <td>${pct(r.recall)}</td><td>${pct(r.precision)}</td><td><b style="color:${r.f1 === best ? "var(--green)" : "inherit"}">${r.f1.toFixed(2)}</b></td><td>${r.seconds.toFixed(1)}s</td><td>${Math.round(r.tokens).toLocaleString()}</td></tr>`).join("")}</tbody></table></div>
    ${barChart(data.full)}` : '<div class="notice info">No full-experiment results yet. Run: <span class="mono">python -m experiments.run_full</span></div>'}
  ${data.report ? `<div class="section-title"><h3>Statistics (ANOVA)</h3><span>from python -m experiments.analyse</span></div><pre>${esc(data.report)}</pre>` : ""}
  <div class="section-title"><h3>Pilot · RAG on/off</h3><span>first 30-task run, single agent</span></div>
  ${data.pilot.length ? `<div class="table-wrap"><table><thead><tr><th>Run</th><th>Questions</th><th>Recall</th><th>Precision</th><th>F1</th></tr></thead><tbody>
    ${data.pilot.map((r) => `<tr><td class="mono">${esc(r.run)}</td><td>${r.questions}</td><td>${pct(r.recall)}</td><td>${pct(r.precision)}</td><td><b>${r.f1.toFixed(2)}</b></td></tr>`).join("")}</tbody></table></div>` : '<p class="muted">None.</p>'}
  <p class="muted" style="font-size:.85rem;margin-top:.8rem">Recall = share of the correct articles found. Precision = share of the AI's answers that were correct. F1 balances both (higher is better).</p>`;
}

// ---------- AI & GDPR rules (information page) ----------
const RULES = [
  { law: "GDPR", title: "When AI is used on personal data", items: [
    ["GDPR Art. 22", "Automated decisions", "People have the right not to be subject to a decision based solely on automated processing that has legal or similarly significant effects. Where it is allowed, they keep the right to human intervention, to give their view and to contest the decision."],
    ["GDPR Art. 13", "Tell people up front", "When data is collected, people must be told if automated decision-making is used, with meaningful information about the logic involved and its likely consequences (Art. 13(2)(f); Art. 14 says the same when data comes from elsewhere)."],
    ["GDPR Art. 15", "Right of access", "People can ask whether automated decision-making is used on them and get the same meaningful information about the logic (Art. 15(1)(h))."],
    ["GDPR Art. 35", "Impact assessment first", "New technology that is likely to create a high risk, such as automated evaluation of people, needs a data protection impact assessment (DPIA) before it starts."],
    ["GDPR Art. 5", "Accuracy and accountability", "Personal data must be accurate, and the organisation must be able to show it follows the rules. AI output is not automatically accurate."],
  ]},
  { law: "AI Act", title: "Duties for people who use AI systems", items: [
    ["AI Act Art. 4", "AI literacy", "Staff who use AI systems need enough knowledge and training to use them properly and understand their limits."],
    ["AI Act Art. 14", "Human oversight", "High-risk AI must be designed so people can oversee it, understand its limits, and decide not to use or to override its output."],
    ["AI Act Art. 12", "Record-keeping", "High-risk AI must log events automatically so its use can be traced later."],
    ["AI Act Art. 26", "Deployer duties", "Organisations using high-risk AI must follow the instructions for use, assign competent human oversight, and keep the logs."],
    ["AI Act Art. 50", "Say it is AI", "People who interact directly with an AI system must be told they are talking to an AI, unless it is obvious."],
    ["AI Act Art. 86", "Right to an explanation", "A person affected by a decision based on certain high-risk AI output can ask for a clear explanation of the AI's role and the main reasons."],
  ]},
];
const HOW = [
  ["Decision support, not a decision", "The agent only drafts a mapping. A person approves, edits or rejects every row, so no decision is made solely by the AI.", "GDPR Art. 22"],
  ["Every answer shows its sources", "Each cited article links to the official EUR-Lex text and the PDF page, so the reviewer can check it.", "AI Act Art. 14"],
  ["Everything is logged", "AI answers, reviewer decisions and feedback go to the audit log with the user and time.", "AI Act Art. 12"],
  ["Feedback, not just yes or no", "Reviewers can say why an answer is wrong (wrong or missing article, too generic) and add a note for the team.", "AI Act Art. 14"],
  ["Clearly labelled as AI", "Answers are marked as AI drafts, with the model name shown.", "AI Act Art. 50"],
];
function rules(el) {
  el.innerHTML = `<div class="notice warn"><span>⚠</span><span><b>Always verify before you rely on an answer.</b> The AI can cite the wrong article or miss one (in testing, even the best setup missed about 1 in 4 correct articles). Use the 🔍 Verify links to read the official EUR-Lex text, then approve, edit or reject.</span></div>
  <div class="glass card" style="margin-bottom:1rem"><h3>Why this page exists</h3><p>Using AI on compliance work is itself covered by GDPR and the EU AI Act. This page summarises the rules that apply to AI and automated decisions, and how this tool follows them. Click any article to read the official text. This is a research prototype and a plain-language summary, not legal advice.</p></div>
  ${RULES.map((g) => `<div class="section-title"><h3>${lawPill(g.law)} ${esc(g.title)}</h3></div>
    <div class="grid g2 rules">${g.items.map(([ref, t, d]) => `<div class="glass card rule"><div class="row" style="justify-content:space-between"><h3>${esc(t)}</h3><button class="btn sm law-open" data-ref="${ref}">${lawPill(ref)} Read ↗</button></div><p>${esc(d)}</p></div>`).join("")}</div>`).join("")}
  <div class="section-title"><h3>How this tool follows them</h3></div>
  <div class="glass"><div class="table-wrap" style="border:0"><table><thead><tr><th>Safeguard</th><th>What it does</th><th>Rule</th></tr></thead><tbody>
    ${HOW.map(([a, b, ref]) => `<tr><td><b>${esc(a)}</b></td><td>${esc(b)}</td><td><button class="btn sm law-open" data-ref="${ref}">${lawPill(ref)}</button></td></tr>`).join("")}
  </tbody></table></div></div>`;
  el.querySelectorAll(".law-open").forEach((b) => (b.onclick = () => openLaw(b.dataset.ref)));
}
async function openLaw(ref) {
  let host = $("#drawer");
  if (!host) { host = document.createElement("div"); host.id = "drawer"; document.body.appendChild(host); }
  host.innerHTML = `<div class="drawer-bg"></div><aside class="drawer wide">
    <header class="dh"><div><div class="crumb">Official source</div><h3>${esc(ref)}</h3></div><button class="icon-btn" id="dclose">✕</button></header>
    <div class="vsplit"><div class="dbody"><section id="vtext"><p class="muted">Loading...</p></section></div><div class="vpdf" id="vpdf"></div></div></aside>`;
  const close = () => (host.innerHTML = "");
  $("#dclose").onclick = close; host.querySelector(".drawer-bg").onclick = close;
  const a = await getArticle(ref);
  if (a.error) { $("#vtext").innerHTML = `<div class="notice bad">${esc(a.error)}</div>`; return; }
  $("#vtext").innerHTML = `<p class="muted" style="font-size:.82rem">${esc(a.title)} · PDF page ${a.page}</p><pre>${esc(a.text)}</pre>
    <div class="row" style="gap:.4rem;margin-top:.6rem"><a class="btn sm" href="${a.pdf}" target="_blank">📄 Open PDF in a new tab</a><a class="btn sm" href="${a.eurlex}" target="_blank">EUR-Lex ↗</a></div>`;
  $("#vpdf").innerHTML = `<iframe src="${a.pdf}" title="Official PDF, page ${a.page}"></iframe>`;
}

// ---------- Audit log ----------
async function audit(el) {
  el.innerHTML = '<p class="muted">Loading...</p>';
  const ev = await api("/api/audit").catch((e) => (toast(e.message, "bad"), []));
  const kinds = [...new Set(ev.map((e) => e.action))];
  let show = new Set(kinds);
  const detail = (e) => { const { time, user, action, ...rest } = e; return rest; };
  const summary = (e) => e.action === "chat" ? e.question : e.action === "document_mapped" ? `${e.file} · ${e.parts} parts` :
    e.action === "human_review_saved" ? `${e.file} · ${Object.entries(e.decisions || {}).map(([k, v]) => `${v} ${k}`).join(", ")}` :
    e.action === "scenario_answered" ? (e.scenario || "").slice(0, 80) :
    e.action === "row_verified" ? `${e.decision}: ${e.requirement} → ${e.articles}${e.reason ? ` · 💬 ${e.reason}` : ""}${e.note ? `: “${e.note}”` : ""}` :
    e.action === "ai_feedback" ? `${e.helpful ? "👍 helpful" : `👎 ${e.reason}`}${e.note ? `: “${e.note}”` : ""} · ${e.where}: ${(e.question || "").slice(0, 70)}` : "";
  const color = { login: "ghost", logout: "ghost", chat: "gdpr", document_mapped: "nis2", human_review_saved: "ok", scenario_answered: "ai", row_verified: "ok", ai_feedback: "warn" };
  const draw = () => {
    el.innerHTML = `<div class="notice info">🛡 Every AI action and every human decision is recorded with time and user, so the system can be checked afterwards (EU AI Act Art. 12 record-keeping, Art. 14 human oversight).</div>
    <div class="row" style="justify-content:space-between;margin-bottom:1rem"><div class="row" style="gap:.4rem">${kinds.map((k) => `<button class="chip" data-k="${k}" style="${show.has(k) ? "border-color:var(--cyan);color:var(--text)" : ""}">${k.replace(/_/g, " ")}</button>`).join("")}</div>
      <a class="btn" href="/api/audit/download">⬇ Download JSONL</a></div>
    ${ev.length ? `<div class="table-wrap"><table><thead><tr><th>Time (UTC)</th><th>User</th><th>Action</th><th>Details</th></tr></thead><tbody>
    ${ev.filter((e) => show.has(e.action)).map((e) => `<tr><td class="mono" style="white-space:nowrap">${esc(e.time.replace("T", " ").slice(0, 19))}</td><td>${esc(e.user)}</td>
      <td><span class="pill ${color[e.action] || "other"}">${esc(e.action.replace(/_/g, " "))}</span></td>
      <td>${esc(summary(e))}${Object.keys(detail(e)).length ? `<details><summary>full record</summary><pre>${esc(JSON.stringify(detail(e), null, 2))}</pre></details>` : ""}</td></tr>`).join("")}
    </tbody></table></div>` : '<div class="notice info">Nothing logged yet.</div>'}`;
    el.querySelectorAll(".chip").forEach((c) => (c.onclick = () => { show.has(c.dataset.k) ? show.delete(c.dataset.k) : show.add(c.dataset.k); draw(); }));
  };
  draw();
}

// ---------- boot ----------
document.querySelectorAll(".shield").forEach((s) => (s.innerHTML = SHIELD));
start().catch(() => showLogin());
