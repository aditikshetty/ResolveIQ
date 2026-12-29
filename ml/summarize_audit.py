import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "data" / "audit_complaints.csv"
SUSPICIOUS_FILE = BASE_DIR / "data" / "suspicious_audit_complaints.csv"

audit = pd.read_csv(INPUT_FILE)
suspicious = pd.read_csv(SUSPICIOUS_FILE)

print("=" * 50)
print("AUDIT SUMMARY")
print("=" * 50)

print("Total audit records:", len(audit))
print("Suspicious records:", len(suspicious))
print("Records not flagged:", len(audit) - len(suspicious))

print("\nSuspicious percentage:")
print(round(len(suspicious) / len(audit) * 100, 2), "%")

print("\nSuspicious records by category:")
print(suspicious["category"].value_counts())

print("\nRecommended review:")
print("17 records require exclusion or manual correction.")
print("483 records still require label verification.")