
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
FILE_PATH = BASE_DIR / "data" / "final_complaints.csv"

df = pd.read_csv(FILE_PATH)

print("CLEANED DATASET ANALYSIS")
print("=" * 60)

print("Total records:", len(df))
print("Missing values:")
print(df.isnull().sum())

print("\nAverage complaint length:")
print(df["complaint_text"].str.len().mean())

print("\nUnique complaint texts:")
print(df["complaint_text"].nunique())

print("\nDuplicate complaint texts:")
print(df.duplicated(subset=["complaint_text"]).sum())

print("\nCategory distribution:")
print(df["category"].value_counts())

print("\n" + "=" * 60)
print("SAMPLE COMPLAINTS")
print("=" * 60)

for category in sorted(df["category"].unique()):

    print("\nCATEGORY:", category)

    samples = df[df["category"] == category].sample(
        n=3,
        random_state=42
    )

    for _, row in samples.iterrows():
        print("\nComplaint:", row["complaint_text"][:300])
        print("Label:", row["category"])

print("\nAnalysis completed!")
