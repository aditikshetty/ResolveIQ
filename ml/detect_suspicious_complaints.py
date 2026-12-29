import pandas as pd
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "data" / "audit_complaints.csv"
OUTPUT_FILE = BASE_DIR / "data" / "suspicious_audit_complaints.csv"

df = pd.read_csv(INPUT_FILE)

patterns = {
    "HTML": r"<[^>]+>",
    "URL": r"https?://\S+",
    "Programming code": r"\b(function|import|return|def)\b",
    "Promotional text": r"\b(newsletter|subscribe|advertisement)\b",
    "Command-line code": r"\bcurl\b"
}

def detect_issues(text):
    issues = []

    for name, pattern in patterns.items():
        if re.search(pattern, str(text), re.IGNORECASE):
            issues.append(name)

    return ", ".join(issues)

df["suspicious_reason"] = df["complaint_text"].apply(detect_issues)

suspicious = df[df["suspicious_reason"] != ""].copy()

suspicious.to_csv(OUTPUT_FILE, index=False)

print("Audit quality check completed!")
print("Total audit records:", len(df))
print("Suspicious records:", len(suspicious))

print("\nCategory distribution:")
print(suspicious["category"].value_counts())

print("\nSaved at:", OUTPUT_FILE)