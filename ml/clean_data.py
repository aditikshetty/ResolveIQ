
import pandas as pd
import re
from pathlib import Path

# Get project file paths
BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "data" / "customer_support_tickets.csv"
OUTPUT_FILE = BASE_DIR / "data" / "cleaned_complaints.csv"

# Load dataset
df = pd.read_csv(INPUT_FILE)

print("Original dataset shape:", df.shape)

# Keep only required columns
df = df[
    ["Ticket Subject", "Ticket Description",
     "Ticket Type", "Ticket Priority"]
].copy()

# Remove rows with missing required values
df.dropna(inplace=True)

# Combine subject and description
df["complaint_text"] = (
    df["Ticket Subject"].astype(str) + " " +
    df["Ticket Description"].astype(str)
)

# Clean text
def clean_text(text):
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    text = text.strip()
    return text

df["complaint_text"] = df["complaint_text"].apply(clean_text)

# Rename target columns
df.rename(columns={
    "Ticket Type": "category",
    "Ticket Priority": "priority"
}, inplace=True)

# Keep only model training columns
df = df[["complaint_text", "category", "priority"]]

# Remove empty text and duplicate records
df = df[df["complaint_text"] != ""]
df.drop_duplicates(inplace=True)

# Save cleaned dataset
df.to_csv(OUTPUT_FILE, index=False)

print("\nData cleaning completed!")
print("Cleaned dataset shape:", df.shape)
print("\nCategory distribution:")
print(df["category"].value_counts())

print("\nPriority distribution:")
print(df["priority"].value_counts())

print("\nSaved cleaned dataset to:", OUTPUT_FILE)
