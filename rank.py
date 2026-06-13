#!/usr/bin/env python3
"""
Redrob Hackathon — Intelligent Candidate Ranking System
Ranks top 100 candidates from 100K pool for Senior AI Engineer role.

Usage:
    python rank.py --candidates ./candidates.jsonl --out ./submission.csv
"""

import json
import csv
import argparse
from datetime import date, datetime
from collections import defaultdict

# ─────────────────────────────────────────────
# CONFIG — tweak weights here if needed
# ─────────────────────────────────────────────

# Must-have AI/ML skills from JD
CORE_SKILLS = {
    # Embeddings & retrieval — highest priority
    "sentence transformers": 10, "sentence-transformers": 10,
    "embeddings": 9, "text embeddings": 9, "embedding": 8,
    "rag": 10, "retrieval augmented generation": 10,
    "vector search": 10, "vector database": 10, "vector db": 10,
    "semantic search": 9, "hybrid search": 9,
    # Vector DBs
    "pinecone": 9, "weaviate": 9, "qdrant": 9, "milvus": 9,
    "faiss": 9, "opensearch": 8, "elasticsearch": 8, "chroma": 8,
    # Ranking & retrieval
    "bm25": 8, "information retrieval": 9, "ranking": 8,
    "learning to rank": 9, "reranking": 9, "re-ranking": 9,
    "recommendation system": 8, "recommender system": 8,
    "search": 7, "retrieval": 9,
    # LLM/NLP
    "llm": 8, "large language models": 8, "nlp": 7,
    "natural language processing": 7, "transformers": 8,
    "fine-tuning": 8, "fine tuning": 8, "finetuning": 8,
    "lora": 7, "qlora": 7, "peft": 7,
    "openai": 5, "huggingface": 7, "hugging face": 7,
    # Evaluation
    "ndcg": 9, "mrr": 9, "map": 7, "a/b testing": 7,
    "evaluation framework": 8, "offline evaluation": 8,
    # Core ML
    "machine learning": 6, "deep learning": 6,
    "xgboost": 6, "gradient boosting": 6,
    "pytorch": 7, "tensorflow": 6,
    "mlops": 7, "model serving": 7, "model deployment": 7,
    # Python
    "python": 6,
    # Bonus nice-to-haves
    "distributed systems": 5, "spark": 4,
    "kafka": 3, "kubernetes": 3, "docker": 3,
    "aws": 3, "gcp": 3, "azure": 3,
}

# Strong negative signals — these hurt score badly
CONSULTING_FIRMS = {
    "tcs", "infosys", "wipro", "accenture", "cognizant",
    "capgemini", "hcl", "tech mahindra", "mphasis",
    "hexaware", "mindtree", "l&t infotech", "ltimindtree",
    "persistent systems", "zensar", "cyient", "niit technologies"
}

# Product/startup companies — positive signal
PRODUCT_COMPANIES_KEYWORDS = {
    "startup", "saas", "platform", "ai", "labs", "technologies",
    "solutions", "systems", "analytics", "data", "intelligence"
}

# Titles that are strong positive signals
GOOD_TITLES = {
    "ai engineer", "ml engineer", "machine learning engineer",
    "data scientist", "research engineer", "nlp engineer",
    "applied scientist", "applied ml", "applied ai",
    "senior engineer", "staff engineer", "principal engineer",
    "search engineer", "ranking engineer", "recommendation",
    "backend engineer", "software engineer", "full stack",
    "data engineer", "platform engineer",
}

# Titles that are strong negative signals
BAD_TITLES = {
    "operations manager", "business analyst", "project manager",
    "marketing manager", "sales manager", "hr manager",
    "customer support", "mechanical engineer", "civil engineer",
    "electrical engineer", "frontend engineer", "ui engineer",
    "ux designer", "graphic designer", "product manager",
    "finance", "accountant", "content writer", "seo",
    "scrum master", "delivery manager",
}

# CV skills (not AI) — keyword stuffing flag
NON_AI_SKILLS = {
    "photoshop", "figma", "illustrator", "content writing",
    "seo", "marketing", "sales", "accounting", "excel basics",
    "powerpoint", "tailwind", "angular", "react", "vue",
    "node.js", "javascript", "typescript", "graphql",
}

# Good locations
PREFERRED_LOCATIONS = {
    "pune", "noida", "delhi", "gurgaon", "gurugram", "ncr",
    "hyderabad", "mumbai", "bangalore", "bengaluru",
    "new delhi", "greater noida",
}

# Education tiers
EDUCATION_SCORE = {
    "tier_1": 10, "tier_2": 7, "tier_3": 4,
    "tier_4": 1, "unknown": 2
}

# ─────────────────────────────────────────────
# HONEYPOT DETECTION
# ─────────────────────────────────────────────

def detect_honeypot(c):
    """
    Returns True if candidate looks like a honeypot.
    Honeypots have subtly impossible profiles.
    """
    flags = 0

    # Check: years of experience vs career history duration
    career_months = sum(j.get("duration_months", 0) for j in c.get("career_history", []))
    career_years = career_months / 12
    stated_years = c["profile"].get("years_of_experience", 0)

    # If career history shows much less time than stated exp
    if stated_years > 3 and career_years < stated_years * 0.4:
        flags += 1

    # Check: expert skills with 0 duration months
    expert_zero_duration = sum(
        1 for s in c.get("skills", [])
        if s.get("proficiency") == "expert" and s.get("duration_months", 1) == 0
    )
    if expert_zero_duration >= 3:
        flags += 1

    # Check: too many "expert" skills (unrealistic)
    expert_count = sum(1 for s in c.get("skills", []) if s.get("proficiency") == "expert")
    if expert_count > 8:
        flags += 1

    # Check: profile_completeness_score perfect but no github, no linkedin
    sig = c.get("redrob_signals", {})
    if (sig.get("profile_completeness_score", 0) == 100
            and sig.get("github_activity_score", -1) == -1
            and not sig.get("linkedin_connected", False)):
        flags += 1

    # Check: salary expectations wildly inconsistent with experience
    exp = stated_years
    sal = sig.get("expected_salary_range_inr_lpa", {})
    sal_max = sal.get("max", 0)
    if exp < 3 and sal_max > 80:
        flags += 1
    if exp > 10 and sal_max < 10:
        flags += 1

    return flags >= 2


# ─────────────────────────────────────────────
# SCORING COMPONENTS
# ─────────────────────────────────────────────

def score_skills(c):
    """Score based on AI/ML skill relevance."""
    skills = c.get("skills", [])
    if not skills:
        return 0.0

    total = 0.0
    max_possible = 0.0

    for skill in skills:
        name = skill.get("name", "").lower().strip()
        proficiency = skill.get("proficiency", "beginner")
        endorsements = min(skill.get("endorsements", 0), 50)
        duration = skill.get("duration_months", 0)

        # Proficiency multiplier
        prof_mult = {"beginner": 0.3, "intermediate": 0.6,
                     "advanced": 0.9, "expert": 1.0}.get(proficiency, 0.3)

        # Endorsement boost (up to 0.3 extra)
        endorse_boost = min(endorsements / 50, 1.0) * 0.3

        # Duration boost (up to 0.2 extra, maxes at 36 months)
        duration_boost = min(duration / 36, 1.0) * 0.2

        # Find skill value
        skill_val = 0
        for key, val in CORE_SKILLS.items():
            if key in name or name in key:
                skill_val = max(skill_val, val)

        if skill_val > 0:
            effective = skill_val * (prof_mult + endorse_boost + duration_boost)
            total += effective

    # Normalize to 0-100
    # A perfect candidate would have ~5 core skills at expert level
    max_possible = sum(sorted(CORE_SKILLS.values(), reverse=True)[:6]) * 1.5
    return min(total / max_possible * 100, 100)


def score_career(c):
    """Score based on career trajectory and company types."""
    history = c.get("career_history", [])
    if not history:
        return 0.0

    score = 50.0  # Start neutral

    consulting_count = 0
    product_count = 0
    ai_title_count = 0
    total_jobs = len(history)

    for job in history:
        company = job.get("company", "").lower()
        title = job.get("title", "").lower()
        duration = job.get("duration_months", 0)
        description = job.get("description", "").lower()

        # Check consulting vs product company
        is_consulting = any(firm in company for firm in CONSULTING_FIRMS)
        if is_consulting:
            consulting_count += 1
            score -= 8
        else:
            product_count += 1
            score += 5

        # Check job title quality
        is_good_title = any(t in title for t in GOOD_TITLES)
        is_bad_title = any(t in title for t in BAD_TITLES)

        if is_good_title:
            ai_title_count += 1
            score += 10
        elif is_bad_title:
            score -= 12

        # Check description for AI work keywords
        ai_keywords_in_desc = sum(
            1 for k in ["embedding", "vector", "rag", "retrieval",
                        "ranking", "recommendation", "nlp", "llm",
                        "machine learning", "deep learning", "search"]
            if k in description
        )
        score += min(ai_keywords_in_desc * 3, 15)

        # Job hopping penalty: < 12 months at multiple places
        if duration < 12 and duration > 0:
            score -= 5

    # Entire career at consulting = heavy penalty
    if consulting_count == total_jobs:
        score -= 25

    # Good if majority of career at product companies
    if product_count > total_jobs * 0.6:
        score += 10

    return max(0, min(score, 100))


def score_experience(c):
    """Score based on years of experience — 5-9 is sweet spot."""
    years = c["profile"].get("years_of_experience", 0)

    if 5 <= years <= 9:
        # Sweet spot — scale within range
        score = 80 + (years - 5) / 4 * 20
    elif years < 5:
        # Too junior
        score = years / 5 * 60
    elif years > 9:
        # Too senior (may want research/architect role)
        score = max(40, 80 - (years - 9) * 5)

    return min(score, 100)


def score_location(c):
    """Score based on location fit."""
    location = c["profile"].get("location", "").lower()
    country = c["profile"].get("country", "").lower()
    willing = c["redrob_signals"].get("willing_to_relocate", False)

    # Not in India at all
    if country != "india":
        if willing:
            return 15  # Very low — outside India, visa issues
        return 5

    # In preferred cities
    if any(city in location for city in PREFERRED_LOCATIONS):
        return 100

    # In India but not preferred city
    if willing:
        return 70
    return 40


def score_education(c):
    """Score based on education tier and relevance."""
    education = c.get("education", [])
    if not education:
        return 30  # Unknown is neutral-low

    best_tier_score = 0
    relevant_field = False

    for edu in education:
        tier = edu.get("tier", "unknown")
        tier_score = EDUCATION_SCORE.get(tier, 2)
        best_tier_score = max(best_tier_score, tier_score)

        field = edu.get("field_of_study", "").lower()
        degree = edu.get("degree", "").lower()

        # Check relevant fields
        if any(f in field for f in [
            "computer science", "information technology",
            "software", "electronics", "electrical",
            "data science", "artificial intelligence",
            "machine learning", "statistics", "mathematics"
        ]):
            relevant_field = True

    score = best_tier_score * 8  # max 80
    if relevant_field:
        score += 20

    return min(score, 100)


def score_behavioral(c):
    """
    Score based on Redrob platform signals.
    This is used as a MULTIPLIER — a great candidate who is
    unreachable is not actually hireable.
    Returns 0.0 to 1.0
    """
    sig = c.get("redrob_signals", {})
    score = 0.0
    total_weight = 0.0

    # Open to work (most important signal)
    w = 3.0
    if sig.get("open_to_work_flag", False):
        score += w * 1.0
    else:
        score += w * 0.2
    total_weight += w

    # Last active date (recency matters a lot)
    w = 3.0
    last_active = sig.get("last_active_date", "2020-01-01")
    try:
        last_dt = datetime.strptime(last_active, "%Y-%m-%d").date()
        days_ago = (date(2026, 6, 13) - last_dt).days
        if days_ago <= 30:
            score += w * 1.0
        elif days_ago <= 90:
            score += w * 0.8
        elif days_ago <= 180:
            score += w * 0.5
        elif days_ago <= 365:
            score += w * 0.2
        else:
            score += w * 0.0  # Inactive > 1 year = not available
    except:
        score += w * 0.3
    total_weight += w

    # Recruiter response rate
    w = 2.5
    rr = sig.get("recruiter_response_rate", 0)
    score += w * rr
    total_weight += w

    # Notice period (lower is better)
    w = 1.5
    notice = sig.get("notice_period_days", 90)
    if notice <= 30:
        score += w * 1.0
    elif notice <= 60:
        score += w * 0.7
    elif notice <= 90:
        score += w * 0.4
    else:
        score += w * 0.1
    total_weight += w

    # GitHub activity (strong signal for engineers)
    w = 2.0
    github = sig.get("github_activity_score", -1)
    if github == -1:
        score += w * 0.2  # No github is slightly negative
    else:
        score += w * (github / 100)
    total_weight += w

    # Interview completion rate
    w = 1.0
    icr = sig.get("interview_completion_rate", 0.5)
    score += w * icr
    total_weight += w

    # Profile completeness
    w = 0.5
    pc = sig.get("profile_completeness_score", 0) / 100
    score += w * pc
    total_weight += w

    # Verified signals (trust indicators)
    w = 0.5
    trust = sum([
        sig.get("verified_email", False),
        sig.get("verified_phone", False),
        sig.get("linkedin_connected", False)
    ]) / 3
    score += w * trust
    total_weight += w

    # Saved by recruiters (market validation)
    w = 1.0
    saved = min(sig.get("saved_by_recruiters_30d", 0), 10)
    score += w * (saved / 10)
    total_weight += w

    return score / total_weight  # Returns 0.0 to 1.0


def is_keyword_stuffer(c):
    """
    Detect keyword stuffers — candidates who list AI skills
    but have no actual AI career history.
    """
    skills = {s["name"].lower() for s in c.get("skills", [])}
    titles = [j.get("title", "").lower() for j in c.get("career_history", [])]
    current_title = c["profile"].get("current_title", "").lower()

    # Count AI skills listed
    ai_skill_count = sum(
        1 for s in skills
        if any(k in s for k in ["ml", "ai", "nlp", "embedding",
                                  "vector", "llm", "rag", "pytorch",
                                  "tensorflow", "machine learning"])
    )

    # Check if any career role is AI-related
    has_ai_career = any(
        any(t in title for t in ["engineer", "scientist", "analyst",
                                  "developer", "architect", "researcher"])
        for title in titles
    )

    # High AI skills but non-technical career = stuffer
    if ai_skill_count >= 3 and not has_ai_career:
        bad_career = any(
            any(b in title for b in BAD_TITLES)
            for title in titles
        )
        if bad_career:
            return True

    # Non-AI keywords dominate their skill list
    non_ai_count = sum(1 for s in skills if s in NON_AI_SKILLS)
    if non_ai_count > len(skills) * 0.6 and ai_skill_count < 3:
        return True

    return False


# ─────────────────────────────────────────────
# MAIN SCORING FUNCTION
# ─────────────────────────────────────────────

def score_candidate(c):
    """
    Compute final composite score for a candidate.
    Returns (score, reasoning_string)
    """
    # Step 1: Honeypot check — disqualify immediately
    if detect_honeypot(c):
        return -1.0, "HONEYPOT"

    # Step 2: Keyword stuffer check — heavy penalty
    stuffer = is_keyword_stuffer(c)

    # Step 3: Compute component scores (0-100 each)
    s_skills = score_skills(c)
    s_career = score_career(c)
    s_experience = score_experience(c)
    s_location = score_location(c)
    s_education = score_education(c)

    # Step 4: Behavioral multiplier (0.0 to 1.0)
    behavioral = score_behavioral(c)

    # Step 5: Weighted composite (before behavioral)
    # Weights tuned for NDCG@10 — skills + career are most important
    raw_score = (
        s_skills      * 0.35 +   # Most important — do they have the skills?
        s_career      * 0.30 +   # Second — is career trajectory right?
        s_experience  * 0.15 +   # Years in the sweet spot
        s_location    * 0.12 +   # Location fit
        s_education   * 0.08     # Education tier
    )

    # Step 6: Apply behavioral multiplier
    # A great candidate who is unreachable gets significantly downweighted
    # behavioral ranges 0-1; we blend it so it can drop score by up to 50%
    behavioral_adj = 0.5 + (behavioral * 0.5)  # 0.5 to 1.0
    final_score = raw_score * behavioral_adj

    # Step 7: Keyword stuffer penalty
    if stuffer:
        final_score *= 0.3

    # Step 8: Generate reasoning
    reasoning = build_reasoning(c, s_skills, s_career, s_experience,
                                 s_location, behavioral, stuffer)

    return round(final_score, 4), reasoning


def build_reasoning(c, s_skills, s_career, s_exp, s_loc, behavioral, stuffer):
    """Build specific, honest 1-2 sentence reasoning for Stage 4 review."""
    profile = c["profile"]
    sig = c["redrob_signals"]

    name = profile.get("anonymized_name", "Candidate")
    title = profile.get("current_title", "Unknown")
    company = profile.get("current_company", "Unknown")
    years = profile.get("years_of_experience", 0)
    location = profile.get("location", "Unknown")
    open_work = sig.get("open_to_work_flag", False)
    github = sig.get("github_activity_score", -1)
    notice = sig.get("notice_period_days", 90)
    response_rate = sig.get("recruiter_response_rate", 0)
    last_active = sig.get("last_active_date", "unknown")

    # Top AI skills
    ai_skills = []
    for skill in c.get("skills", []):
        sname = skill.get("name", "").lower()
        for key in CORE_SKILLS:
            if key in sname or sname in key:
                ai_skills.append(skill["name"])
                break
    ai_skills = list(dict.fromkeys(ai_skills))[:4]  # top 4 unique

    parts = []

    # Sentence 1: Profile summary
    skill_str = ", ".join(ai_skills) if ai_skills else "limited AI skills"
    parts.append(
        f"{years:.1f}yr {title} at {company} with relevant skills: {skill_str}."
    )

    # Sentence 2: Key signals and concerns
    concerns = []
    positives = []

    if open_work:
        positives.append("open to work")
    else:
        concerns.append("not marked open to work")

    if github > 60:
        positives.append(f"strong GitHub ({github:.0f}/100)")
    elif github == -1:
        concerns.append("no GitHub linked")
    elif github < 20:
        concerns.append(f"low GitHub activity ({github:.0f}/100)")

    if notice <= 30:
        positives.append(f"{notice}d notice")
    elif notice > 90:
        concerns.append(f"long notice period ({notice}d)")

    if response_rate > 0.7:
        positives.append(f"high recruiter response rate ({response_rate:.0%})")
    elif response_rate < 0.3:
        concerns.append(f"low response rate ({response_rate:.0%})")

    if stuffer:
        concerns.append("AI skills may be keyword-stuffed given non-technical career")

    if s_loc < 40:
        concerns.append(f"located in {location}, outside preferred cities")

    sig2_parts = []
    if positives:
        sig2_parts.append("; ".join(positives[:2]))
    if concerns:
        sig2_parts.append("concerns: " + "; ".join(concerns[:2]))

    if sig2_parts:
        parts.append(" | ".join(sig2_parts) + ".")

    return " ".join(parts)


# ─────────────────────────────────────────────
# MAIN PIPELINE
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidates", default="candidates.jsonl",
                        help="Path to candidates.jsonl")
    parser.add_argument("--out", default="submission.csv",
                        help="Output CSV path")
    args = parser.parse_args()

    print(f"Loading candidates from {args.candidates}...")
    candidates = []
    with open(args.candidates, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                candidates.append(json.loads(line))

    print(f"Loaded {len(candidates)} candidates. Scoring...")

    # Score all candidates
    results = []
    honeypot_count = 0
    stuffer_count = 0

    for i, c in enumerate(candidates):
        if i % 10000 == 0:
            print(f"  Processing {i}/{len(candidates)}...")

        score, reasoning = score_candidate(c)

        if reasoning == "HONEYPOT":
            honeypot_count += 1
            continue

        results.append({
            "candidate_id": c["candidate_id"],
            "score": score,
            "reasoning": reasoning,
        })

    print(f"Honeypots detected and excluded: {honeypot_count}")
    print(f"Scoring complete. Ranking top 100...")

    # Sort by score descending
    results.sort(key=lambda x: (-x["score"], x["candidate_id"]))

    # Take top 100
    top100 = results[:100]

    # Assign ranks
    for i, r in enumerate(top100):
        r["rank"] = i + 1

    # Write CSV
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["candidate_id", "rank", "score", "reasoning"])
        for r in top100:
            writer.writerow([
                r["candidate_id"],
                r["rank"],
                r["score"],
                r["reasoning"]
            ])

    print(f"\n✅ Submission written to {args.out}")
    print(f"\nTop 10 candidates:")
    for r in top100[:10]:
        print(f"  Rank {r['rank']:>3} | Score {r['score']:.4f} | "
              f"{r['candidate_id']} | {r['reasoning'][:80]}...")


if __name__ == "__main__":
    main()
