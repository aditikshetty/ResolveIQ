
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "data" / "final_complaints.csv"
OUTPUT_FILE = BASE_DIR / "data" / "conflicting_complaints.csv"

df = pd.read_csv(INPUT_FILE)

# Find texts associated with more than one category
category_counts = (
    df.groupby("complaint_text")["category"]
    .nunique()
)

conflicting_texts = category_counts[
    category_counts > 1
].index

# Extract every record involved
conflicts = df[
    df["complaint_text"].isin(conflicting_texts)
].copy()

# Sort for easier inspection
conflicts = conflicts.sort_values(
    by=["complaint_text", "category"]
)

conflicts.to_csv(OUTPUT_FILE, index=False)

print("Conflict export completed!")
print("Conflicting text groups:", len(conflicting_texts))
print("Total conflicting records:", len(conflicts))
print("Category distribution:")
print(conflicts["category"].value_counts())

print("\nSaved at:", OUTPUT_FILE)
