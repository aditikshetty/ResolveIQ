
import pandas as pd
from pathlib import Path

# Get the project directory
BASE_DIR = Path(__file__).resolve().parent

# Load original dataset
file_path = BASE_DIR / "data" / "customer_support_tickets.csv"

df = pd.read_csv(file_path)

print("Dataset loaded successfully!")
print("Total records:", len(df))

print("\nCATEGORY LABEL INSPECTION")
print("=" * 70)

# Inspect five examples from each category
for category in sorted(df["Ticket Type"].unique()):

    print("\nCATEGORY:", category)
    print("-" * 70)

    category_data = df[df["Ticket Type"] == category]

    samples = category_data.sample(
        n=min(5, len(category_data)),
        random_state=42
    )

    for _, row in samples.iterrows():

        print("\nSubject:", row["Ticket Subject"])

        print(
            "Description:",
            str(row["Ticket Description"])[:400]
        )

        print("Assigned label:", row["Ticket Type"])

        print("-" * 50)

print("\n" + "=" * 70)
print("INSPECTION COMPLETED!")
