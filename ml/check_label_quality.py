
import pandas as pd
from pathlib import Path

# Get project directory
BASE_DIR = Path(__file__).resolve().parent

# Dataset path
file_path = BASE_DIR / "data" / "customer_support_tickets.csv"

# Load dataset
df = pd.read_csv(file_path)

print("Dataset loaded successfully!")
print("Total records:", len(df))


# STEP 1: Display complaint examples for each category

for category in df["Ticket Type"].unique():

    print("\n" + "=" * 70)
    print("CATEGORY:", category)
    print("=" * 70)

    samples = df[df["Ticket Type"] == category].head(5)

    for index, row in samples.iterrows():

        print("\nSubject:", row["Ticket Subject"])
        print("Description:", row["Ticket Description"])
        print("Actual Category:", row["Ticket Type"])


# STEP 2: Check identical complaint text with different labels

df["complaint_text"] = (
    df["Ticket Subject"].astype(str)
    + " "
    + df["Ticket Description"].astype(str)
).str.lower().str.strip()

label_counts = df.groupby("complaint_text")["Ticket Type"].nunique()

conflicts = label_counts[label_counts > 1]

print("\n" + "=" * 70)
print("IDENTICAL TEXT WITH DIFFERENT CATEGORIES")
print("=" * 70)

print("Number of conflicting texts:", len(conflicts))


# STEP 3: Display category distribution

print("\n" + "=" * 70)
print("CATEGORY DISTRIBUTION")
print("=" * 70)

print(df["Ticket Type"].value_counts())


# STEP 4: Check category examples with their descriptions

print("\n" + "=" * 70)
print("SAMPLE COMPLAINTS FOR REVIEW")
print("=" * 70)

for category in df["Ticket Type"].unique():

    sample = df[df["Ticket Type"] == category].sample(
        n=min(3, len(df[df["Ticket Type"] == category])),
        random_state=42
    )

    print("\nCategory:", category)

    for _, row in sample.iterrows():
        print("-", row["Ticket Subject"])
        print(" ", row["Ticket Description"])


print("\nLabel quality inspection completed!")
