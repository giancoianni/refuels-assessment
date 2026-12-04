from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone

from config import MAX_DATA_AGE_DAYS

from extract import (
    discover_resources,
    get_file_metadata,
    generate_release_id,
    validate_release,
    download_csv
)

from transform import (
    load_csv_files,
    validate_data,
    transform_data
)

from database import (
    initialize_database,
    is_release_processed,
    load_snapshot
)

def check_data_freshness(source_modified_at):
    age = datetime.now(timezone.utc) - source_modified_at

    if age.total_seconds() > MAX_DATA_AGE_DAYS * 86400:
        print(
            f"WARNING: Source data is {age.days} days old. "
            f"Expected maximum age: {MAX_DATA_AGE_DAYS} days."
        )
    else:
        print(f"Source data age: {age.days} days")

def main():
    initialize_database()

    resources = discover_resources()

    metadata = [
        get_file_metadata(resource)
        for resource in resources
    ]

    source_modified_at = validate_release(metadata)
    check_data_freshness(source_modified_at)

    release_id = generate_release_id(metadata)

    print(f"Detected release: {release_id}")

    if is_release_processed(release_id):
        print("Release already processed. Nothing to do.")
        return

    print("New release detected")

    with TemporaryDirectory() as directory:
        for resource, file_metadata in zip(resources, metadata):

            region = resource["name"].removeprefix(
                "OLBSLicenceReport_"
            )

            filename = region.lower().replace(" ", "_") + ".csv"

            destination = Path(directory) / filename

            print(f"Downloading {region}...")

            checksum = download_csv(
                resource,
                destination,
                expected_metadata=file_metadata
            )

            file_metadata["sha256"] = checksum

        raw_data = load_csv_files(directory)

        validate_data(raw_data)

        licences = transform_data(raw_data)

        load_snapshot(
            raw_data,
            licences,
            release_id,
            source_modified_at,
            metadata
        )

    print("Pipeline completed successfully")


if __name__ == "__main__":
    main()