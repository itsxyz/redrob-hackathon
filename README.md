\# Redrob Hackathon — Intelligent Candidate Ranker



Ranks top 100 candidates from 100K pool for Senior AI Engineer role.



\## Setup

```bash

pip install streamlit

```



\## Run the ranker

```bash

python rank.py --candidates ./candidates.jsonl --out ./submission.csv

```



\## Run the demo app

```bash

streamlit run app.py

```



\## Approach

Rule-based ranker with 5 scoring components:

\- Skills (35%) — RAG, vector DBs, embeddings, NLP

\- Career (30%) — product companies, AI job titles

\- Experience (15%) — 5-9 year sweet spot

\- Location (12%) — Pune/Noida/Bangalore preferred

\- Education (8%) — institution tier



Combined with behavioral signal multiplier (availability, GitHub, response rate).

Honeypot detection and keyword stuffer penalties built in.

