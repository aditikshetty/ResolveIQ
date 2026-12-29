
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
FILE_PATH = BASE_DIR / "data" / "final_complaints.csv"

df = pd.read_csv(FILE_PATH)

# Find identical complaint texts assigned to multiple categories
label_counts = (
    df.groupby("complaint_text")["category"]
    .nunique()
)

conflicting_texts = label_counts[label_counts > 1].index

conflicts = df[
    df["complaint_text"].isin(conflicting_texts)
].sort_values("complaint_text")

print("CATEGORY CONFLICT ANALYSIS")
print("=" * 65)

print("Total complaint records:", len(df))
print("Unique complaint texts:", df["complaint_text"].nunique())
print("Texts with conflicting labels:", len(conflicting_texts))
print("Records involved in conflicts:", len(conflicts))

print("\nCONFLICTING EXAMPLES")
print("=" * 65)

for text, group in conflicts.groupby("complaint_text"):

    print("\nComplaint:")
    print(text[:350])

    print("\nAssigned categories:")
    print(group["category"].value_counts().to_dict())

    print("-" * 65)

    # Display only 10 conflict groups
    if text == conflicts.groupby("complaint_text").groups.keys().__iter__().__next__():
        pass

    if conflicts.groupby("complaint_text").ngroups > 10:
        break

print("\nAnalysis completed!")
