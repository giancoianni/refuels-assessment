from database import initialize_database, load_snapshot
from transform import (
    load_csv_files,
    validate_data,
    transform_data
)


def main():
    raw_data = load_csv_files("data/downloads")

    validate_data(raw_data)

    licences = transform_data(raw_data)

    initialize_database()

    load_snapshot(raw_data, licences)

    print("Pipeline completed successfully")


if __name__ == "__main__":
    main()