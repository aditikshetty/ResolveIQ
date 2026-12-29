
import pandas as pd
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "data" / "customer_support_tickets.csv"
OUTPUT_FILE = BASE_DIR / "data" / "quality_complaints.csv"

df = pd.read_csv(INPUT_FILE)

print("Original records:", len(df))

# Combine subject and description
df["complaint_text"] = (
    df["Ticket Subject"].fillna("").astype(str)
    + " "
    + df["Ticket Description"].fillna("").astype(str)
)

# Normalize text
def clean_text(text):
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    text = text.strip()
    return text

df["complaint_text"] = df["complaint_text"].apply(clean_text)

# Remove empty complaints
df = df[df["complaint_text"].str.len() >= 30].copy()

# Remove duplicate text with the same category
df = df.drop_duplicates(
    subset=["complaint_text", "Ticket Type"]
)

# Flag obvious placeholder or corrupted content.
# These records are flagged, not automatically deleted.
suspicious_patterns = [
    r"raw paste data",
    r"ifndef",
    r"define __file__",
    r"git is a git remote",
    r"\[email protected\]",
    r"product purchase policy",
]

def is_suspicious(text):
    return any(
        re.search(pattern, text)
        for pattern in suspicious_patterns
    )

df["needs_review"] = df["complaint_text"].apply(is_suspicious)

# Keep only required fields
result = df[
    ["complaint_text", "Ticket Type", "Ticket Priority", "needs_review"]
].rename(columns={
    "Ticket Type": "category",
    "Ticket Priority": "priority"
})

result.to_csv(OUTPUT_FILE, index=False)

print("\nQuality dataset created!")
print("Total records retained:", len(result))
print("Records flagged for review:", result["needs_review"].sum())
print("Records not flagged:", (~result["needs_review"]).sum())

print("\nCategory distribution:")
print(result["category"].value_counts())

print("\nSaved at:", OUTPUT_FILE)
