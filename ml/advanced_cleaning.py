
import pandas as pd
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "data" / "quality_complaints.csv"
OUTPUT_FILE = BASE_DIR / "data" / "final_complaints.csv"

df = pd.read_csv(INPUT_FILE)

def clean_complaint(text):

    text = str(text).lower()

    # Remove email addresses
    text = re.sub(
        r'\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b',
        ' ',
        text
    )

    # Remove URLs
    text = re.sub(
        r'https?://\S+|www\.\S+',
        ' ',
        text
    )

    # Remove common corrupted fragments
    unwanted_patterns = [
        r'raw paste data',
        r'ifndef',
        r'define __file__',
        r'git is a git remote',
        r'product purchase policy',
        r'\[email protected\]',
    ]

    for pattern in unwanted_patterns:
        text = re.sub(pattern, ' ', text)

    # Normalize spaces
    text = re.sub(r'\s+', ' ', text)

    return text.strip()


df["complaint_text"] = df["complaint_text"].apply(clean_complaint)

# Remove empty text
df = df[df["complaint_text"].str.len() >= 30].copy()

# Remove exact duplicate text with the same category
df = df.drop_duplicates(
    subset=["complaint_text", "category"]
)

# Keep only useful columns
df = df[
    ["complaint_text", "category", "priority"]
]

df.to_csv(OUTPUT_FILE, index=False)

print("Advanced cleaning completed!")
print("Total records:", len(df))
print("\nCategory distribution:")
print(df["category"].value_counts())

print("\nSaved at:", OUTPUT_FILE)
