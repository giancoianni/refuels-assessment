import os
from datetime import datetime, timezone

import pandas as pd
import psycopg
import pytest

from database import (
    get_connection,
    initialize_database,
    load_snapshot,
    is_release_processed
)


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Database integration tests require a test database"
)


def test_snapshot_rollback(monkeypatch):
    monkeypatch.setenv("POSTGRES_HOST", "localhost")
    monkeypatch.setenv("POSTGRES_PORT", "5433")

    initialize_database()

    raw_data = pd.DataFrame([{
        "GeographicRegion": "West of England",
        "LicenceNumber": "OH001",
        "LicenceType": "Restricted",
        "OperatorName": "Test Operator",
        "OperatorType": "Company",
        "CorrespondenceAddress": "Test Address",
        "OCAddress": "Test Centre",
        "TransportManager": None,
        "NumberOfVehiclesAuthorised": 15,
        "NumberOfTrailersAuthorised": None,
        "VehiclesSpecified": 10,
        "TrailersSpecified": 0,
        "DirectorOrPartner": None,
        "LicenceStatus": "lsts_valid",
        "ContinuationDate": "2030-01-01",
        "CompanyRegNumber": "00123456"
    }])

    licences = pd.DataFrame([{
        "LicenceNumber": "OH001",
        "LicenceType": "Restricted",
        "LicenceStatus": "lsts_valid",
        "NumberOfVehiclesAuthorised": 15,
        "VehiclesSpecified": 10,
        "IsGoodsLicence": True
    }])

    timestamp = datetime.now(timezone.utc)

    # Load a successful snapshot.
    load_snapshot(
        raw_data,
        licences,
        "test-valid-release",
        timestamp,
        []
    )

    assert is_release_processed("test-valid-release")

    # Create an invalid snapshot.
    invalid_licences = licences.copy()
    invalid_licences["VehiclesSpecified"] = -10

    invalid_raw = raw_data.copy()
    invalid_raw["VehiclesSpecified"] = 20

    # PostgreSQL should reject the negative vehicle count.
    with pytest.raises(psycopg.errors.CheckViolation):
        load_snapshot(
            invalid_raw,
            invalid_licences,
            "test-invalid-release",
            timestamp,
            []
        )

    # Verify that the previous snapshot survived.
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT licence_number, vehicles_specified
                FROM operator_licences
            """)

            assert cursor.fetchall() == [("OH001", 10)]

            cursor.execute("""
                SELECT licence_number, vehicles_specified
                FROM raw_operator_licences
            """)

            assert cursor.fetchall() == [("OH001", 10)]

            cursor.execute("""
                SELECT COUNT(*)
                FROM processed_releases
                WHERE release_id = 'test-invalid-release'
            """)

            assert cursor.fetchone()[0] == 0

    assert is_release_processed("test-valid-release")