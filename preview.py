import csv
with open('submission.csv') as f:
    reader = csv.DictReader(f)
    for row in reader:
        if int(row['rank']) <= 10:
            print(f"Rank {row['rank']} | {row['candidate_id']} | Score {row['score']}")
            print(f"  {row['reasoning']}")
            print()