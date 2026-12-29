
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

file_path = BASE_DIR / "data" / "quality_complaints.csv"

df = pd.read_csv(file_path)

flagged = df[df["needs_review"] == True]

print("TOTAL FLAGGED RECORDS:", len(flagged))
print("=" * 70)

for index, row in flagged.head(20).iterrows():

    print("\nRecord:", index)
    print("Category:", row["category"])
    print("Priority:", row["priority"])
    print("Complaint:", row["complaint_text"][:500])
    print("-" * 70)

print("\nFlagged record inspection completed!")
