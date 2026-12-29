
import pandas as pd

# Load the customer support dataset
file_path = "ml/data/customer_support_tickets.csv"

df = pd.read_csv(file_path)

# 1. Display dataset dimensions
print("\n--- Dataset Shape ---")
print(df.shape)

# 2. Display column names
print("\n--- Column Names ---")
print(df.columns.tolist())

# 3. Display first five records
print("\n--- First Five Records ---")
print(df.head())

# 4. Display missing values
print("\n--- Missing Values ---")
print(df.isnull().sum())

# 5. Display actual complaint categories
if "Ticket Type" in df.columns:
    print("\n--- Complaint Categories ---")
    print(df["Ticket Type"].value_counts())

# 6. Display actual priority labels
if "Ticket Priority" in df.columns:
    print("\n--- Complaint Priorities ---")
    print(df["Ticket Priority"].value_counts())

# 7. Check duplicate records
print("\n--- Duplicate Rows ---")
print(df.duplicated().sum())

# 8. Check empty complaint subjects
print("\n--- Empty Subjects ---")
print(df["Ticket Subject"].astype(str).str.strip().eq("").sum())

# 9. Check empty complaint descriptions
print("\n--- Empty Descriptions ---")
print(df["Ticket Description"].astype(str).str.strip().eq("").sum())

# 10. Check category distribution
print("\n--- Category Distribution (%) ---")
print(df["Ticket Type"].value_counts(normalize=True) * 100)

# 11. Check priority distribution
print("\n--- Priority Distribution (%) ---")
print(df["Ticket Priority"].value_counts(normalize=True) * 100)
