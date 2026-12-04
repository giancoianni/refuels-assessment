from datetime import datetime, timezone

import pytest

from extract import (
    EXPECTED_REGIONS,
    validate_resources,
    generate_release_id,
    validate_release
)


def make_resources():
    return [
        {"name": f"OLBSLicenceReport_{region}"}
        for region in sorted(EXPECTED_REGIONS)
    ]


def test_complete_resources():
    validate_resources(make_resources())


def test_missing_region():
    resources = make_resources()[:-1]

    with pytest.raises(RuntimeError, match="Missing"):
        validate_resources(resources)


def test_duplicate_region():
    resources = make_resources()
    resources.append(resources[0])

    with pytest.raises(RuntimeError, match="Duplicate"):
        validate_resources(resources)


def test_release_id_independent_of_order():
    metadata = [
        {"name": "Wales", "version_id": "v1", "etag": None},
        {"name": "Scotland", "version_id": "v2", "etag": None}
    ]

    assert generate_release_id(metadata) == generate_release_id(
        list(reversed(metadata))
    )


def test_release_id_changes_with_new_version():
    metadata = [
        {"name": "Wales", "version_id": "v1", "etag": None}
    ]

    original_id = generate_release_id(metadata)

    metadata[0]["version_id"] = "v2"

    assert generate_release_id(metadata) != original_id


def test_consistent_release_timestamps():
    metadata = [
        {"last_modified": "Mon, 30 Nov 2026 23:02:40 GMT"},
        {"last_modified": "Mon, 30 Nov 2026 23:02:41 GMT"}
    ]

    result = validate_release(metadata)

    assert result == datetime(
        2026, 11, 30, 23, 2, 41, tzinfo=timezone.utc
    )


def test_inconsistent_release_timestamps():
    metadata = [
        {"last_modified": "Mon, 30 Nov 2026 23:02:40 GMT"},
        {"last_modified": "Mon, 23 Nov 2026 23:02:40 GMT"}
    ]

    with pytest.raises(RuntimeError, match="Inconsistent"):
        validate_release(metadata)