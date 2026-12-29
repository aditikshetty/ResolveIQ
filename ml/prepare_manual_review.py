import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

AUDIT_FILE = BASE_DIR / "data" / "audit_complaints.csv"
SUSPICIOUS_FILE = BASE_DIR / "data" / "suspicious_audit_complaints.csv"

OUTPUT_FILE = BASE_DIR / "data" / "manual_review.csv"

audit = pd.read_csv(AUDIT_FILE)
suspicious = pd.read_csv(SUSPICIOUS_FILE)

# Remove suspicious records from the audit sample
review = audit[
    ~audit["complaint_text"].isin(suspicious["complaint_text"])
].copy()

# Add review columns
review["verified_category"] = ""
review["review_status"] = ""

review.to_csv(OUTPUT_FILE, index=False)

print("Manual review file created!")
print("Total records:", len(review))

print("\nRecords by category:")
print(review["category"].value_counts())

print("\nSaved at:", OUTPUT_FILE)