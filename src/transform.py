from pathlib import Path

import pandas as pd


def load_csv_files(directory):
    files = sorted(Path(directory).glob("*.csv"))

    if len(files) != 8:
        raise RuntimeError(
            f"Expected 8 CSV files, found {len(files)}"
        )

    frames = []

    for file in files:
        df = pd.read_csv(
            file,
            dtype={
                "LicenceNumber": "string",
                "CompanyRegNumber": "string"
            }
        )

        print(f"Loaded {file.name}: {len(df):,} rows")

        frames.append(df)

    return pd.concat(frames, ignore_index=True)

REQUIRED_COLUMNS = {
    "LicenceNumber",
    "LicenceType",
    "LicenceStatus",
    "NumberOfVehiclesAuthorised",
    "VehiclesSpecified"
}

LICENCE_LEVEL_COLUMNS = [
    "LicenceType",
    "LicenceStatus",
    "NumberOfVehiclesAuthorised",
    "VehiclesSpecified"
]


def validate_data(df):
    if df.empty:
        raise RuntimeError("Dataset is empty")

    missing_columns = REQUIRED_COLUMNS - set(df.columns)

    if missing_columns:
        raise RuntimeError(
            f"Missing required columns: {missing_columns}"
        )

    for column in REQUIRED_COLUMNS:
        if df[column].isna().any():
            raise RuntimeError(
                f"Missing values in required column: {column}"
            )

    for column in [
        "VehiclesSpecified",
        "NumberOfVehiclesAuthorised"
    ]:
        values = pd.to_numeric(df[column], errors="raise")

        if (values < 0).any() or (values % 1 != 0).any():
            raise RuntimeError(
                f"Invalid vehicle counts in {column}"
            )

        df[column] = values.astype("int64")

    consistency = (
        df.groupby("LicenceNumber")[LICENCE_LEVEL_COLUMNS]
        .nunique(dropna=False)
    )

    conflicts = consistency[consistency.gt(1).any(axis=1)]

    if not conflicts.empty:
        raise RuntimeError(
            f"Conflicting attributes found in "
            f"{len(conflicts)} licences"
        )

    print("Data validation passed")

def transform_data(df):
    columns = [
        "LicenceNumber",
        *LICENCE_LEVEL_COLUMNS
    ]

    licences = (
        df[columns]
        .drop_duplicates(subset=["LicenceNumber"])
        .copy()
    )

    licences["IsGoodsLicence"] = (
        licences["LicenceNumber"].str.startswith("O")
    )

    return licences

if __name__ == "__main__":
    raw_data = load_csv_files("data/downloads")

    validate_data(raw_data)

    licences = transform_data(raw_data)

    valid_goods = licences[
        licences["IsGoodsLicence"]
        & (licences["LicenceStatus"] == "lsts_valid")
    ]

    print("\n--- NATIONAL STATISTICS ---")
    print(f"Raw rows: {len(raw_data):,}")
    print(f"Unique licences: {len(licences):,}")
    print(f"Exact duplicates: {raw_data.duplicated().sum():,}")

    print("\n--- LICENCE STATUSES ---")
    print(licences["LicenceStatus"].value_counts())

    print("\n--- LICENCE PREFIXES ---")
    print(licences["LicenceNumber"].str[:2].value_counts())

    print("\n--- GOODS VEHICLE STATISTICS ---")
    print(f"Goods licences: {licences['IsGoodsLicence'].sum():,}")
    print(f"Valid goods licences: {len(valid_goods):,}")
    print(
        f"Specified goods vehicles: "
        f"{valid_goods['VehiclesSpecified'].sum():,}"
    )