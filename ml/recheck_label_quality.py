import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INPUT_FILE = BASE_DIR / "data" / "training_complaints.csv"

df = pd.read_csv(INPUT_FILE)

print("DATASET OVERVIEW")
print("=" * 50)

print("Total records:", len(df))
print("Missing values:")
print(df.isnull().sum())

print("\nCategory distribution:")
print(df["category"].value_counts())

print("\nRANDOM COMPLAINT EXAMPLES")
print("=" * 50)

for category in df["category"].unique():

    print(f"\nCATEGORY: {category}")
    print("-" * 50)

    samples = df[df["category"] == category].sample(
        n=min(5, len(df[df["category"] == category])),
        random_state=42
    )

    for _, row in samples.iterrows():
        print("Complaint:", row["complaint_text"][:400])
        print()