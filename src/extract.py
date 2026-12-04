
import requests, hashlib, json
from pathlib import Path
from email.utils import parsedate_to_datetime

from config import (
    API_URL,
    DATASET_ID,
    HTTP_TIMEOUT,
    DOWNLOAD_TIMEOUT,
    RELEASE_TOLERANCE_SECONDS
)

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
        timeout=HTTP_TIMEOUT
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
        timeout=DOWNLOAD_TIMEOUT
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

def download_csv(resource, destination, expected_metadata=None):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = destination.with_suffix(".csv.part")

    checksum = hashlib.sha256()
    bytes_downloaded = 0

    try:
        with requests.get(
            resource["url"],
            stream=True,
            timeout=DOWNLOAD_TIMEOUT,
            headers={"Accept-Encoding": "identity"}
        ) as response:

            response.raise_for_status()

            if expected_metadata is not None:
                if expected_metadata["version_id"]:
                    header = "x-amz-version-id"
                    expected = expected_metadata["version_id"]
                else:
                    header = "ETag"
                    expected = expected_metadata["etag"]

                if response.headers.get(header) != expected:
                    raise RuntimeError(
                        f"Source version changed during download: "
                        f"{resource['name']}"
                    )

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

def generate_release_id(metadata):
    release_files = []

    for file in sorted(metadata, key=lambda x: x["name"]):

        version = file["version_id"] or file["etag"]

        if not version:
            raise RuntimeError(
                f"No version identifier available for {file['name']}"
            )

        release_files.append({
            "name": file["name"],
            "version": version
        })

    serialized = json.dumps(release_files, sort_keys=True)

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()

def validate_release(metadata):
    timestamps = [
        parsedate_to_datetime(file["last_modified"])
        for file in metadata
    ]

    earliest = min(timestamps)
    latest = max(timestamps)

    difference = (latest - earliest).total_seconds()

    if difference > RELEASE_TOLERANCE_SECONDS:
        raise RuntimeError(
        "Inconsistent source release: regional files "
        f"were modified {difference:.0f} seconds apart. "
        f"Maximum allowed: {RELEASE_TOLERANCE_SECONDS} seconds."
    )

    return latest

if __name__ == "__main__":
    resources = discover_resources()

    metadata = [
        get_file_metadata(resource)
        for resource in resources
    ]

    release_id = generate_release_id(metadata)

    print(f"Release ID: {release_id}")