import streamlit as st
import json
import csv
import io
from datetime import date, datetime

st.set_page_config(page_title="Redrob AI Candidate Ranker", layout="wide")

st.title("🤖 Redrob — Intelligent Candidate Ranker")
st.markdown("**Senior AI Engineer Role** | Upload up to 100 candidates to rank them.")

# ── Import scoring functions from rank.py ──
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from rank import (
    score_candidate, detect_honeypot, is_keyword_stuffer
)

# ── File Upload ──
st.sidebar.header("Upload Candidates")
uploaded_file = st.sidebar.file_uploader(
    "Upload candidates JSON or JSONL file",
    type=["json", "jsonl"]
)

st.sidebar.markdown("---")
st.sidebar.markdown("**Accepts:**")
st.sidebar.markdown("- `.jsonl` — one candidate per line")
st.sidebar.markdown("- `.json` — array of candidates")
st.sidebar.markdown("- Max 100 candidates for demo")

if uploaded_file is None:
    st.info("👈 Upload a candidates file from the sidebar to get started.")
    st.markdown("### How it works")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Skills Score", "35%", "RAG, Vector DBs, Embeddings")
    with col2:
        st.metric("Career Score", "30%", "Product cos, AI titles")
    with col3:
        st.metric("Behavioral Score", "Multiplier", "Engagement & availability")

    col4, col5 = st.columns(2)
    with col4:
        st.metric("Experience Score", "15%", "5-9 year sweet spot")
    with col5:
        st.metric("Location Score", "12%", "Pune/Noida/Bangalore")
    st.stop()

# ── Load candidates ──
content = uploaded_file.read().decode("utf-8")
candidates = []

try:
    # Try JSONL first
    for line in content.strip().split("\n"):
        line = line.strip()
        if line:
            candidates.append(json.loads(line))
except:
    try:
        # Try JSON array
        candidates = json.loads(content)
    except:
        st.error("Could not parse file. Please upload valid JSON or JSONL.")
        st.stop()

# Limit to 100 for demo
if len(candidates) > 100:
    candidates = candidates[:100]
    st.warning(f"Demo limited to 100 candidates. Loaded first 100.")

st.success(f"✅ Loaded {len(candidates)} candidates. Ranking...")

# ── Score candidates ──
results = []
progress = st.progress(0)

for i, c in enumerate(candidates):
    score, reasoning = score_candidate(c)
    if reasoning != "HONEYPOT" and score > 0:
        results.append({
            "candidate_id": c["candidate_id"],
            "name": c["profile"]["anonymized_name"],
            "title": c["profile"]["current_title"],
            "company": c["profile"]["current_company"],
            "experience": c["profile"]["years_of_experience"],
            "location": c["profile"]["location"],
            "score": score,
            "reasoning": reasoning,
            "open_to_work": c["redrob_signals"]["open_to_work_flag"],
            "github": c["redrob_signals"]["github_activity_score"],
            "notice": c["redrob_signals"]["notice_period_days"],
        })
    progress.progress((i + 1) / len(candidates))

# Sort and rank
results.sort(key=lambda x: (-x["score"], x["candidate_id"]))
for i, r in enumerate(results):
    r["rank"] = i + 1

progress.empty()
st.success(f"✅ Ranked {len(results)} candidates!")

# ── Display Results ──
st.markdown("## 🏆 Top Candidates")

for r in results[:10]:
    with st.expander(
        f"#{r['rank']} — {r['name']} | {r['title']} @ {r['company']} | Score: {r['score']:.2f}"
    ):
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Experience", f"{r['experience']:.1f} yrs")
        col2.metric("Location", r["location"])
        col3.metric("GitHub Score", r["github"] if r["github"] != -1 else "N/A")
        col4.metric("Notice Period", f"{r['notice']}d")

        st.markdown(f"**Open to Work:** {'✅' if r['open_to_work'] else '❌'}")
        st.markdown(f"**Reasoning:** {r['reasoning']}")

# ── Download CSV ──
st.markdown("## 📥 Download Ranked CSV")

output = io.StringIO()
writer = csv.writer(output)
writer.writerow(["candidate_id", "rank", "score", "reasoning"])
for r in results:
    writer.writerow([r["candidate_id"], r["rank"], r["score"], r["reasoning"]])

st.download_button(
    label="Download submission.csv",
    data=output.getvalue(),
    file_name="submission.csv",
    mime="text/csv"
)