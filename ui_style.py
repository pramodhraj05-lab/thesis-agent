"""Look and feel of the website: colours, cards, header. Only design, no logic."""
import html
import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, button, input, textarea { font-family: 'Inter', sans-serif; }
.block-container { padding-top: 3.5rem; max-width: 1200px; }
.kpi { margin-bottom: 1rem; }

/* dark sidebar */
section[data-testid="stSidebar"] { background: linear-gradient(180deg, #0F172A 0%, #1E1B4B 100%); }
section[data-testid="stSidebar"] * { color: #E2E8F0 !important; }
section[data-testid="stSidebar"] .stButton button { background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.18); }
section[data-testid="stSidebar"] [role="radiogroup"] label { padding: .45rem .6rem; border-radius: 10px; margin-bottom: 2px; }
section[data-testid="stSidebar"] [role="radiogroup"] label:hover { background: rgba(255,255,255,.08); }

/* page header */
.hero { background: linear-gradient(120deg, #4F46E5 0%, #7C3AED 55%, #0EA5E9 100%);
        border-radius: 20px; padding: 2rem 2.2rem; color: white; margin-bottom: 1.4rem;
        box-shadow: 0 10px 30px rgba(79,70,229,.25); }
.hero h1 { color: white; font-size: 2rem; font-weight: 800; margin: 0 0 .3rem 0; padding: 0; }
.hero p { color: rgba(255,255,255,.9); font-size: 1.02rem; margin: 0; }
.hero .tag { display: inline-block; background: rgba(255,255,255,.18); border-radius: 999px;
             padding: .2rem .7rem; font-size: .78rem; margin-bottom: .7rem; letter-spacing: .03em; }

/* cards */
.card { background: white; border: 1px solid #E2E8F0; border-radius: 16px; padding: 1.1rem 1.2rem;
        box-shadow: 0 1px 3px rgba(15,23,42,.05); height: 100%; }
.card h3 { font-size: 1rem; margin: .2rem 0 .3rem 0; padding: 0; }
.card p { color: #475569; font-size: .9rem; margin: 0; }
.card .icon { font-size: 1.5rem; }
.kpi { background: white; border: 1px solid #E2E8F0; border-radius: 16px; padding: 1rem 1.2rem; }
.kpi .v { font-size: 1.8rem; font-weight: 800; color: #4F46E5; }
.kpi .l { color: #64748B; font-size: .85rem; }

/* pipeline diagram */
.flow { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; margin: .5rem 0 1rem 0; }
.flow .step { background: white; border: 1px solid #C7D2FE; border-radius: 12px; padding: .6rem .8rem;
              font-size: .86rem; font-weight: 600; color: #3730A3; }
.flow .step small { display: block; font-weight: 400; color: #64748B; }
.flow .arrow { color: #A5B4FC; font-size: 1.2rem; }

.badge { display: inline-block; padding: .15rem .55rem; border-radius: 999px; font-size: .78rem; font-weight: 600;
         margin: 0 .25rem .25rem 0; }
.b-gdpr { background: #DBEAFE; color: #1E40AF; }
.b-nis2 { background: #DCFCE7; color: #166534; }
.b-ai { background: #FCE7F3; color: #9D174D; }
.b-other { background: #F1F5F9; color: #334155; }
div[data-testid="stMetric"] { background: white; border: 1px solid #E2E8F0; border-radius: 14px; padding: .8rem 1rem; }
</style>
"""

def apply():
    st.markdown(CSS, unsafe_allow_html=True)

def hero(title, text, tag="MSc thesis prototype"):
    st.markdown(f'<div class="hero"><span class="tag">{tag}</span><h1>{title}</h1><p>{text}</p></div>',
                unsafe_allow_html=True)

def card(icon, title, text):
    return f'<div class="card"><div class="icon">{icon}</div><h3>{title}</h3><p>{text}</p></div>'

def kpi(value, label):
    return f'<div class="kpi"><div class="v">{value}</div><div class="l">{label}</div></div>'

def flow(steps):
    """steps = [(title, small text), ...] drawn as boxes joined by arrows."""
    parts = [f'<div class="step">{t}<small>{s}</small></div>' for t, s in steps]
    return '<div class="flow">' + '<span class="arrow">→</span>'.join(parts) + '</div>'

def badges(articles):
    """Coloured pills per law, e.g. GDPR blue, NIS2 green, AI Act pink."""
    out = []
    for a in articles:
        low = a.lower()
        cls = "b-gdpr" if low.startswith("gdpr") else "b-nis2" if low.startswith("nis2") else \
              "b-ai" if low.startswith("ai act") else "b-other"
        out.append(f'<span class="badge {cls}">{html.escape(a)}</span>')
    return " ".join(out)
