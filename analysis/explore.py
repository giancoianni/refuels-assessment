from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

df = pd.read_csv(
    DATA_DIR / "OLBSLicenceReport_West of England.csv"
)

print("\n--- DATASET DIMENSIONS ---")
print(df.shape)

print("\n--- DATASET INFORMATION ---")
df.info()

print("\n--- MISSING VALUES ---")
print(df.isna().sum())


print("\n--- DUPLICATE ANALYSIS ---")

print("Total rows:", len(df))

print("Unique licences:", df["LicenceNumber"].nunique())

print("Exact duplicate rows:", df.duplicated().sum())

print("Repeated licence occurrences:",
      df.duplicated(subset=["LicenceNumber"]).sum())

print("\n--- MOST REPEATED LICENCES ---")

print(df["LicenceNumber"].value_counts().head(10))


print("\n--- SINGLE LICENCE ANALYSIS ---")

licence = df[df["LicenceNumber"] == "OH0209424"]

print(licence.nunique(dropna=False))

print("\n--- VEHICLE COUNT CONSISTENCY ---")

vehicle_counts = df.groupby("LicenceNumber")["VehiclesSpecified"].nunique()

print(vehicle_counts.value_counts())


print("\n--- LICENCE TYPES ---")
print(df["LicenceType"].value_counts())

print("\n--- LICENCE STATUSES ---")
print(df["LicenceStatus"].value_counts())

print("\n--- LICENCE NUMBER PREFIXES ---")
print(df["LicenceNumber"].str[:2].value_counts())

print("\n--- PREFIX VS LICENCE TYPE ---")
print(pd.crosstab(
    df["LicenceNumber"].str[:2],
    df["LicenceType"]
).to_string())


print("\n--- LICENCE LEVEL CONSISTENCY ---")

columns = [
    "LicenceType",
    "LicenceStatus",
    "NumberOfVehiclesAuthorised",
    "VehiclesSpecified"
]

consistency = df.groupby("LicenceNumber")[columns].nunique()

print((consistency > 1).sum())


print("\n--- REGIONAL VEHICLE TOTAL ---")

licences = df.drop_duplicates(subset=["LicenceNumber"])

goods_licences = licences[
    licences["LicenceNumber"].str.startswith("O")
]

valid_goods_licences = goods_licences[
    goods_licences["LicenceStatus"] == "lsts_valid"
]

print("Total source rows:", len(df))
print("Unique licences:", len(licences))
print("Goods licences:", len(goods_licences))
print("Valid goods licences:", len(valid_goods_licences))

print("Total specified goods vehicles:",
      valid_goods_licences["VehiclesSpecified"].sum())
