CREATE TABLE IF NOT EXISTS raw_operator_licences (
    geographic_region TEXT,
    licence_number TEXT NOT NULL,
    licence_type TEXT NOT NULL,
    operator_name TEXT,
    operator_type TEXT,
    correspondence_address TEXT,
    oc_address TEXT,
    transport_manager TEXT,
    vehicles_authorised INTEGER NOT NULL,
    trailers_authorised INTEGER,
    vehicles_specified INTEGER NOT NULL,
    trailers_specified INTEGER,
    director_or_partner TEXT,
    licence_status TEXT NOT NULL,
    continuation_date TEXT,
    company_reg_number TEXT
);

CREATE TABLE IF NOT EXISTS operator_licences (
    licence_number TEXT PRIMARY KEY,
    licence_type TEXT NOT NULL,
    licence_status TEXT NOT NULL,
    vehicles_authorised INTEGER NOT NULL
        CHECK (vehicles_authorised >= 0),
    vehicles_specified INTEGER NOT NULL
        CHECK (vehicles_specified >= 0),
    is_goods_licence BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS processed_releases (
    release_id TEXT PRIMARY KEY,

    processed_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    source_modified_at TIMESTAMPTZ NOT NULL,

    raw_row_count INTEGER NOT NULL,

    licence_count INTEGER NOT NULL,

    specified_goods_vehicles BIGINT NOT NULL,

    file_metadata JSONB NOT NULL
);