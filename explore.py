import json
from collections import Counter

# Load first 50 candidates from sample file
with open("sample_candidates.json") as f:
    sample = json.load(f)

print(f"Total sample candidates: {len(sample)}")
print(f"\n── Candidate #1 Overview ──")

c = sample[0]
print(f"ID         : {c['candidate_id']}")
print(f"Name       : {c['profile']['anonymized_name']}")
print(f"Headline   : {c['profile']['headline']}")
print(f"Location   : {c['profile']['location']}, {c['profile']['country']}")
print(f"Experience : {c['profile']['years_of_experience']} years")
print(f"Title      : {c['profile']['current_title']}")
print(f"Company    : {c['profile']['current_company']}")

print(f"\n── Skills ──")
for skill in c['skills'][:5]:
    print(f"  {skill['name']} | {skill['proficiency']} | {skill['endorsements']} endorsements")

print(f"\n── Redrob Signals ──")
sig = c['redrob_signals']
print(f"  Open to work       : {sig['open_to_work_flag']}")
print(f"  Last active        : {sig['last_active_date']}")
print(f"  Response rate      : {sig['recruiter_response_rate']}")
print(f"  GitHub score       : {sig['github_activity_score']}")
print(f"  Notice period      : {sig['notice_period_days']} days")
print(f"  Expected salary    : {sig['expected_salary_range_inr_lpa']} LPA")
print(f"  Willing to relocate: {sig['willing_to_relocate']}")

print(f"\n── Career History ──")
for job in c['career_history'][:3]:
    print(f"  {job['title']} @ {job['company']} ({job['duration_months']} months)")

print(f"\n── Education ──")
for edu in c['education']:
    print(f"  {edu['degree']} in {edu['field_of_study']} @ {edu['institution']} (Tier: {edu.get('tier','unknown')})")

print(f"\n\n══ Quick Stats Across 50 Sample Candidates ══")

exp_years = [c['profile']['years_of_experience'] for c in sample]
print(f"Avg experience     : {sum(exp_years)/len(exp_years):.1f} years")

open_to_work = sum(1 for c in sample if c['redrob_signals']['open_to_work_flag'])
print(f"Open to work       : {open_to_work}/50")

locations = [c['profile']['country'] for c in sample]
print(f"Top countries      : {Counter(locations).most_common(5)}")

skills_flat = [s['name'] for c in sample for s in c['skills']]
print(f"Top 10 skills      : {Counter(skills_flat).most_common(10)}")

titles = [c['profile']['current_title'] for c in sample]
print(f"Top 5 titles       : {Counter(titles).most_common(5)}")