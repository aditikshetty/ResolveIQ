import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "data" / "training_complaints.csv"
OUTPUT_FILE = BASE_DIR / "data" / "audit_complaints.csv"

df = pd.read_csv(INPUT_FILE)

# Select 100 records from each category
audit_df = (
    df.groupby("category", group_keys=False)
    .sample(n=100, random_state=42)
    .copy()
)

# Add a column for manual verification
audit_df["label_correct"] = ""

audit_df.to_csv(OUTPUT_FILE, index=False)

print("Audit dataset created!")
print("Total audit records:", len(audit_df))
print("\nRecords per category:")
print(audit_df["category"].value_counts())
print("\nSaved at:", OUTPUT_FILE)