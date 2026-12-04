
import requests, hashlib
from pathlib import Path

API_URL = "https://ckan.publishing.service.gov.uk/api/3/action/package_show"

DATASET_ID = "2a67d1ee-8f1b-43a3-8bc6-e8772d162a3c"

EXPECTED_REGIONS = {
    "East of England",
    "North East of England",
    "North West of England",
    "Scotland",
    "London and the South East of England",
    "Wales",
    "West Midlands",
    "West of England",
}

def discover_resources():
    response = requests.get(
        API_URL,
        params={"id": DATASET_ID},
        timeout=30
    )

    response.raise_for_status()

    metadata = response.json()

    if not metadata["success"]:
        raise RuntimeError("Dataset metadata request failed")

    resources = metadata["result"]["resources"]

    csv_resources = [
        resource
        for resource in resources
        if resource["format"].strip().upper() == "CSV"
    ]

    validate_resources(csv_resources)
    
    return csv_resources

def validate_resources(resources):
    regions = [
        resource["name"].removeprefix("OLBSLicenceReport_")
        for resource in resources
    ]

    actual_regions = set(regions)

    missing = EXPECTED_REGIONS - actual_regions
    unexpected = actual_regions - EXPECTED_REGIONS

    if missing or unexpected:
        raise RuntimeError(
            f"Invalid regional resources. "
            f"Missing: {missing}. "
            f"Unexpected: {unexpected}"
        )

    if len(regions) != len(actual_regions):
        raise RuntimeError("Duplicate regional resources found")

def get_file_metadata(resource):
    response = requests.head(
        resource["url"],
        allow_redirects=True,
        timeout=30
    )

    response.raise_for_status()

    return {
        "name": resource["name"],
        "url": resource["url"],
        "etag": response.headers.get("ETag"),
        "last_modified": response.headers.get("Last-Modified"),
        "version_id": response.headers.get("x-amz-version-id"),
        "content_length": response.headers.get("Content-Length")
    }

def download_csv(resource, destination):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = destination.with_suffix(".csv.part")

    checksum = hashlib.sha256()
    bytes_downloaded = 0

    try:
        with requests.get(
            resource["url"],
            stream=True,
            timeout=60,
            headers={"Accept-Encoding": "identity"}
        ) as response:

            response.raise_for_status()

            expected_size = response.headers.get("Content-Length")

            with temporary_path.open("wb") as file:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        file.write(chunk)
                        checksum.update(chunk)
                        bytes_downloaded += len(chunk)

            if expected_size is not None:
                if bytes_downloaded != int(expected_size):
                    raise RuntimeError(
                        f"Incomplete download: {resource['name']}. "
                        f"Expected {expected_size} bytes, "
                        f"received {bytes_downloaded} bytes."
                    )

            if bytes_downloaded == 0:
                raise RuntimeError(
                    f"Empty download: {resource['name']}"
                )

        temporary_path.replace(destination)

        return checksum.hexdigest()

    finally:
        temporary_path.unlink(missing_ok=True)

if __name__ == "__main__":
    resources = discover_resources()

    total_bytes = 0

    for resource in resources:
        metadata = get_file_metadata(resource)

        region = resource["name"].removeprefix(
            "OLBSLicenceReport_"
        )

        filename = region.lower().replace(" ", "_") + ".csv"

        destination = Path("data/downloads") / filename

        print(f"\nDownloading {region}...")

        checksum = download_csv(resource, destination)

        file_size = destination.stat().st_size
        total_bytes += file_size

        print(f"Size: {file_size} bytes")
        print(f"SHA-256: {checksum}")
        print(f"Last modified: {metadata['last_modified']}")

    print("\n--- DOWNLOAD COMPLETE ---")
    print(f"Files downloaded: {len(resources)}")
    print(f"Total size: {total_bytes / 1_000_000:.2f} MB")