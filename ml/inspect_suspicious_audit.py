import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "data" / "suspicious_audit_complaints.csv"

df = pd.read_csv(INPUT_FILE)

for category in df["category"].unique():

    print("\n" + "=" * 70)
    print("CATEGORY:", category)
    print("=" * 70)

    samples = df[df["category"] == category]

    for _, row in samples.iterrows():
        print("\nComplaint:", row["complaint_text"])
        print("Suspicious reason:", row["suspicious_reason"])
        print("Assigned category:", row["category"])
        print("-" * 50)