from pathlib import Path

import psycopg
import pandas as pd
from psycopg.types.json import Jsonb

from config import get_db_config


def get_connection():
    return psycopg.connect(**get_db_config())


def initialize_database():
    schema_path = (
        Path(__file__).resolve().parent.parent
        / "sql"
        / "schema.sql"
    )

    schema = schema_path.read_text()

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(schema)

    print("Database schema initialized")


def load_snapshot(
    raw_data,
    licences,
    release_id,
    source_modified_at,
    file_metadata
):
    raw_data = raw_data.copy()

    raw_columns = [
        "GeographicRegion",
        "LicenceNumber",
        "LicenceType",
        "OperatorName",
        "OperatorType",
        "CorrespondenceAddress",
        "OCAddress",
        "TransportManager",
        "NumberOfVehiclesAuthorised",
        "NumberOfTrailersAuthorised",
        "VehiclesSpecified",
        "TrailersSpecified",
        "DirectorOrPartner",
        "LicenceStatus",
        "ContinuationDate",
        "CompanyRegNumber"
    ]

    raw_data = raw_data[raw_columns]

    for column in [
        "NumberOfTrailersAuthorised",
        "TrailersSpecified"
    ]:
        raw_data[column] = pd.to_numeric(
            raw_data[column], errors="raise"
        ).astype("Int64")

    with get_connection() as conn:
        with conn.cursor() as cursor:

            cursor.execute("""
                TRUNCATE TABLE
                    raw_operator_licences,
                    operator_licences
            """)

            copy_dataframe(
                cursor,
                "raw_operator_licences",
                raw_data
            )

            copy_dataframe(
                cursor,
                "operator_licences",
                licences
            )

            cursor.execute("""
                SELECT COALESCE(SUM(vehicles_specified), 0)
                FROM operator_licences
                WHERE is_goods_licence = TRUE
                  AND licence_status = 'lsts_valid'
            """)

            vehicle_total = cursor.fetchone()[0]

            cursor.execute("""
                INSERT INTO processed_releases (
                    release_id,
                    source_modified_at,
                    raw_row_count,
                    licence_count,
                    specified_goods_vehicles,
                    file_metadata
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (release_id) DO UPDATE SET
                    processed_at = CURRENT_TIMESTAMP,
                    source_modified_at = EXCLUDED.source_modified_at,
                    raw_row_count = EXCLUDED.raw_row_count,
                    licence_count = EXCLUDED.licence_count,
                    specified_goods_vehicles =
                        EXCLUDED.specified_goods_vehicles,
                    file_metadata = EXCLUDED.file_metadata
            """, (
                release_id,
                source_modified_at,
                len(raw_data),
                len(licences),
                vehicle_total,
                Jsonb(file_metadata)
            ))

    print(f"Loaded {len(raw_data):,} raw records")
    print(f"Loaded {len(licences):,} unique licences")
    print(f"Specified goods vehicles: {vehicle_total:,}")
    print(f"Successfully processed release: {release_id}")

def is_release_processed(release_id):
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT release_id
                FROM processed_releases
                ORDER BY processed_at DESC
                LIMIT 1
            """)

            result = cursor.fetchone()

            return result is not None and result[0] == release_id

if __name__ == "__main__":
    initialize_database()

def copy_dataframe(cursor, table_name, df):
    query = psycopg.sql.SQL(
        "COPY {} FROM STDIN"
    ).format(
        psycopg.sql.Identifier(table_name)
    )

    with cursor.copy(query) as copy:
        for row in df.itertuples(index=False, name=None):
            clean_row = tuple(
                None if pd.isna(value) else value
                for value in row
            )

            copy.write_row(clean_row)