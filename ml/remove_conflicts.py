import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "data" / "final_complaints.csv"
CONFLICT_FILE = BASE_DIR / "data" / "conflicting_complaints.csv"
OUTPUT_FILE = BASE_DIR / "data" / "training_complaints.csv"

# Load datasets
df = pd.read_csv(INPUT_FILE)
conflicts = pd.read_csv(CONFLICT_FILE)

# Identify complaint texts with conflicting categories
conflicting_texts = conflicts["complaint_text"].unique()

# Remove every record belonging to those complaint texts
clean_df = df[
    ~df["complaint_text"].isin(conflicting_texts)
].copy()

# Save experimental training dataset
clean_df.to_csv(OUTPUT_FILE, index=False)

print("Conflict removal completed!")
print("Original records:", len(df))
print("Removed records:", len(df) - len(clean_df))
print("Remaining records:", len(clean_df))

print("\nRemaining category distribution:")
print(clean_df["category"].value_counts())

print("\nSaved at:", OUTPUT_FILE)