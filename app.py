import json
import re
from collections import Counter

import streamlit as st
import ollama

# ----------------------------
# Page setup + Light SaaS UI CSS
# ----------------------------
st.set_page_config(page_title="AI Marketing Intelligence", layout="wide")

st.markdown(
    """
<style>
/* Light background + readable text */
html, body, [data-testid="stAppViewContainer"]{
  background: linear-gradient(180deg, #f7f8fc 0%, #ffffff 45%, #f7fbff 100%) !important;
  color: #111827 !important;
}

/* Remove extra top padding */
.block-container { padding-top: 1rem; padding-bottom: 2rem; max-width: 1200px; }

/* Header */
.hero{
  border: 1px solid #e5e7eb;
  background: linear-gradient(135deg, #eef2ff 0%, #ecfeff 45%, #ffffff 100%);
  border-radius: 18px;
  padding: 18px 18px;
  margin-bottom: 14px;
}
.hero-title{
  font-size: 1.55rem;
  font-weight: 800;
  margin: 0;
  color: #0f172a;
}
.hero-sub{
  margin-top: 6px;
  color: #475569;
  font-size: 0.96rem;
}
.badges{ margin-top: 10px; }
.badge{
  display:inline-block;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 0.78rem;
  border: 1px solid #e5e7eb;
  background: #ffffff;
  color: #334155;
  margin-right: 8px;
}

/* Cards */
.card{
  border: 1px solid #e5e7eb;
  background: #ffffff;
  border-radius: 18px;
  padding: 14px 16px;
  box-shadow: 0 10px 25px rgba(15, 23, 42, 0.06);
}
.small-muted{ color: #64748b; font-size: 0.9rem; }

/* Inputs */
[data-testid="stTextArea"] textarea,
[data-testid="stTextInput"] input{
  border-radius: 14px !important;
  border: 1px solid #e5e7eb !important;
  background: #ffffff !important;
  color: #0f172a !important;
}
[data-testid="stTextArea"] textarea:focus,
[data-testid="stTextInput"] input:focus{
  border-color: #6366f1 !important;
  box-shadow: 0 0 0 3px rgba(99,102,241,0.18) !important;
}

/* Buttons */
div.stButton > button{
  border-radius: 12px !important;
  padding: 0.55rem 0.9rem !important;
  font-weight: 700 !important;
  border: 1px solid #e5e7eb !important;
  background: #ffffff !important;
  color: #0f172a !important;
  transition: all 160ms ease !important;
}
div.stButton > button:hover{
  transform: translateY(-1px);
  border-color: #cbd5e1 !important;
  background: #f8fafc !important;
}

/* Primary button */
button[kind="primary"]{
  background: linear-gradient(135deg, #4f46e5, #06b6d4) !important;
  color: white !important;
  border: 0 !important;
}
button[kind="primary"]:hover{
  filter: brightness(1.05);
}

/* Metrics */
[data-testid="stMetric"]{
  border: 1px solid #e5e7eb;
  background: #ffffff;
  border-radius: 16px;
  padding: 12px 14px;
  box-shadow: 0 10px 25px rgba(15, 23, 42, 0.05);
}

/* Tabs */
.stTabs [data-baseweb="tab"]{
  background: #ffffff !important;
  border-radius: 12px !important;
  border: 1px solid #e5e7eb !important;
  margin-right: 8px;
  color: #0f172a !important;
}
.stTabs [aria-selected="true"]{
  background: linear-gradient(135deg, #eef2ff, #ecfeff) !important;
  border-color: #c7d2fe !important;
}

/* Sidebar light */
section[data-testid="stSidebar"]{
  background: #ffffff !important;
  border-right: 1px solid #e5e7eb !important;
}
</style>
""",
    unsafe_allow_html=True,
)

# ----------------------------
# Sidebar
# ----------------------------
with st.sidebar:
    st.markdown("## ⚙️ Settings")
    model_name = st.text_input(
        "Ollama model name",
        value="llama3",
        help="Use exact name from `ollama list` (example: llama3 or llama3:latest)",
    )
    max_ads = st.slider("Max ads", 5, 80, 25, 5)
    lang_mode = st.selectbox("Output language", ["Mixed (BD)", "English"], index=0)
    st.markdown("---")
    st.markdown("### ✅ Quick tips")
    st.write("• Keep blank line between ads")
    st.write("• Use 20–30 ads for best insights")
    st.write("• If model error → `ollama list`")

# ----------------------------
# Hero header
# ----------------------------
st.markdown(
    """
<div class="hero">
  <div class="hero-title">AI Marketing Intelligence Platform</div>
  <div class="hero-sub">Competitor Ad Analyzer • Hooks • Angles • Offers • Emotions • CTAs (Local AI with Ollama)</div>
  <div class="badges">
    <span class="badge">User-friendly UI</span>
    <span class="badge">Offline & Free</span>
    <span class="badge">Agency Report</span>
  </div>
</div>
""",
    unsafe_allow_html=True,
)

# ----------------------------
# Helpers
# ----------------------------
def split_ads(text: str, limit: int) -> list[str]:
    text = (text or "").strip()
    if not text:
        return []
    chunks = [c.strip() for c in re.split(r"\n\s*\n+", text) if c.strip()]
    if len(chunks) <= 1:
        chunks = [l.strip() for l in text.splitlines() if l.strip()]

    cleaned, seen = [], set()
    for c in chunks:
        c2 = re.sub(r"\s+", " ", c).strip()
        if len(c2) < 15:
            continue
        key = c2.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(c2)
    return cleaned[:limit]


ALLOWED = {
    "angles": ["Price/Discount", "Quality/Premium", "Scarcity/Urgency", "Trust/Proof", "Problem-Solution", "Lifestyle", "General"],
    "offers": ["Discount", "Free Delivery", "COD", "Bundle/Combo", "B1G1", "None/Unclear"],
    "emotions": ["Urgency", "Trust", "Aspiration", "Fear", "Relief", "Pride", "Belonging", "Curiosity", "Neutral"],
    "ctas": ["Inbox/DM", "Order Now", "Call/WhatsApp", "Shop Now", "Visit Store", "Neutral"],
}


def analyze_ads_with_ollama(ads: list[str], model: str) -> list[dict]:
    prompt = f"""
You are a marketing intelligence analyst for the Bangladesh market.
For EACH ad text, extract labels and a short hook.

Return ONLY valid JSON (no markdown, no extra text):
An array of objects in the SAME ORDER as the ads.

Allowed labels:
- angle: {ALLOWED["angles"]}
- offer: {ALLOWED["offers"]}
- emotion: {ALLOWED["emotions"]}
- cta: {ALLOWED["ctas"]}

Output schema for each item:
{{
  "angle": "...",
  "offer": "...",
  "emotion": "...",
  "cta": "...",
  "hook": "short scroll-stopper line (max 14 words)"
}}

Ads:
{json.dumps(ads, ensure_ascii=False)}
""".strip()

    resp = ollama.chat(
        model=model,
        messages=[
            {"role": "system", "content": "Return only JSON. No extra text."},
            {"role": "user", "content": prompt},
        ],
        options={"temperature": 0.2},
    )

    content = (resp.get("message", {}).get("content") or "").strip()
    match = re.search(r"\[\s*{.*}\s*\]\s*$", content, flags=re.DOTALL)
    if match:
        content = match.group(0)
    return json.loads(content)


def top_label(items: list[str], default="N/A") -> str:
    return Counter(items).most_common(1)[0][0] if items else default


# ----------------------------
# Input
# ----------------------------
sample_ads = """Eid Sale! 40% discount on premium panjabi. Free delivery all over Bangladesh. Inbox now to order.

Limited stock! Original quality t-shirt at best price. Cash on delivery available. Order today.

New arrival skincare combo! Buy 1 get 1 offer. Trusted by thousands. Shop now!
"""

left, right = st.columns([2.2, 1])

with left:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("### 📥 Paste competitor ads")
    st.markdown('<div class="small-muted">Keep a blank line between ads. Best results with 20–30 ads.</div>', unsafe_allow_html=True)

    raw = st.text_area("Ads", height=260, label_visibility="collapsed", key="ads_box")

    b1, b2, b3 = st.columns(3)
    with b1:
        if st.button("🧪 Load sample"):
            st.session_state["ads_box"] = sample_ads
            st.rerun()
    with b2:
        analyze_clicked = st.button("⚡ Analyze", type="primary")
    with b3:
        if st.button("🧹 Clear"):
            st.session_state["ads_box"] = ""
            st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)

with right:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("### ✅ How to use")
    st.write("1) Open Meta Ad Library")
    st.write("2) Copy competitor ad texts")
    st.write("3) Paste here (blank line between)")
    st.write("4) Click **Analyze**")
    st.markdown("---")
    st.markdown("### 🔧 Troubleshoot")
    st.write("• If model not found → `ollama list`")
    st.write("• Use exact name: `llama3:latest`")
    st.markdown("</div>", unsafe_allow_html=True)

# ----------------------------
# Output
# ----------------------------
if analyze_clicked:
    ads = split_ads(st.session_state.get("ads_box", ""), max_ads)

    if not ads:
        st.error("Paste some ad text first (separate ads with blank lines).")
        st.stop()

    with st.spinner("Analyzing with Ollama local AI..."):
        try:
            results = analyze_ads_with_ollama(ads, model_name)
        except Exception as e:
            st.error(f"Ollama AI analysis failed: {e}")
            st.info("Tip: Run `ollama list` and set the exact model name (e.g., llama3:latest).")
            st.stop()

    angles = [r.get("angle", "General") for r in results]
    offers = [r.get("offer", "None/Unclear") for r in results]
    emotions = [r.get("emotion", "Neutral") for r in results]
    ctas = [r.get("cta", "Neutral") for r in results]
    hooks = [r.get("hook", "").strip() for r in results if (r.get("hook") or "").strip()]

    top_angle = top_label(angles)
    top_offer = top_label(offers)
    top_emotion = top_label(emotions)
    top_cta = top_label(ctas)

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Ads analyzed", str(len(results)))
    m2.metric("Top angle", top_angle)
    m3.metric("Top offer", top_offer)
    m4.metric("Top emotion", top_emotion)
    m5.metric("Top CTA", top_cta)

    tab1, tab2, tab3, tab4 = st.tabs(["📊 Report", "🪝 Hooks", "🧾 JSON", "⬇️ Export"])

    with tab1:
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.subheader("Angles")
            for k, v in Counter(angles).most_common(8):
                st.write(f"- {k}: {v}")
        with c2:
            st.subheader("Offers")
            for k, v in Counter(offers).most_common(8):
                st.write(f"- {k}: {v}")
        with c3:
            st.subheader("Emotions")
            for k, v in Counter(emotions).most_common(8):
                st.write(f"- {k}: {v}")
        with c4:
            st.subheader("CTAs")
            for k, v in Counter(ctas).most_common(8):
                st.write(f"- {k}: {v}")

        st.markdown("---")
        st.subheader("Strategy Summary")
        if lang_mode == "Mixed (BD)":
            st.write(f"✅ Competitors mainly use **{top_angle}** + **{top_offer}** to trigger **{top_emotion}**. CTA: **{top_cta}**.")
            st.write("📌 Next 7 days: 3টা ad বানাও (top angle), 2টা offer test করো, Inbox vs Order Now split test করো।")
        else:
            st.write(f"Competitors mostly use **{top_angle}** + **{top_offer}** to trigger **{top_emotion}**. CTA: **{top_cta}**.")
            st.write("Next 7 days: Create 3 ads with top angle, test 2 offers, split-test Inbox vs Order Now.")

    with tab2:
        st.subheader("Hook Swipe File (Top 30)")
        for h in hooks[:30]:
            st.write("•", h)

    with tab3:
        st.subheader("Per-ad extracted labels")
        for i, r in enumerate(results, start=1):
            st.markdown(f"#### Ad {i}")
            st.json(r)

    with tab4:
        export = {
            "meta": {"ads_analyzed": len(results), "model": model_name},
            "summary": {
                "top_angle": top_angle,
                "top_offer": top_offer,
                "top_emotion": top_emotion,
                "top_cta": top_cta,
            },
            "items": results,
        }
        st.download_button(
            "Download JSON report",
            data=json.dumps(export, ensure_ascii=False, indent=2),
            file_name="competitor_report.json",
            mime="application/json",
        )
        st.info("Next upgrade: PDF export + creative brief + ad copy generator.")