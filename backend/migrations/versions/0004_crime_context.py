from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():

    op.execute('''
        CREATE TABLE saferoute.crime_datasets (
            dataset_id TEXT PRIMARY KEY,
            dataset_kind TEXT NOT NULL,
            source_filename TEXT NOT NULL,
            source_sha256 TEXT NOT NULL,
            record_count INTEGER NOT NULL,
            imported_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CHECK (dataset_kind IN ('statistics', 'boundaries')),
            CHECK (record_count >= 0)
        )
    ''')

    op.execute('''
        CREATE TABLE saferoute.crime_statistics (
            dataset_id TEXT NOT NULL REFERENCES
                saferoute.crime_datasets(dataset_id)
                ON DELETE CASCADE,
            record_number INTEGER NOT NULL,
            region TEXT NOT NULL,
            parent_area TEXT,
            area_name TEXT NOT NULL,
            spatial_resolution TEXT NOT NULL,
            reporting_year INTEGER NOT NULL,
            crime_category TEXT NOT NULL,
            registered_cases INTEGER NOT NULL,
            reported_population NUMERIC,
            reported_crime_rate NUMERIC,
            reported_area_sq_km NUMERIC,
            source_reference TEXT,
            raw_record JSONB NOT NULL,
            source_verified BOOLEAN NOT NULL DEFAULT FALSE,
            scoring_eligible BOOLEAN NOT NULL DEFAULT FALSE,
            PRIMARY KEY (dataset_id, record_number),
            CHECK (registered_cases >= 0),
            CHECK (reporting_year >= 1900),
            CHECK (NOT scoring_eligible OR source_verified)
        )
    ''')

    op.execute('''
        CREATE INDEX ix_crime_statistics_area
        ON saferoute.crime_statistics
        (region, area_name, reporting_year, crime_category)
    ''')

    op.execute('''
        CREATE TABLE saferoute.police_jurisdictions (
            dataset_id TEXT NOT NULL REFERENCES
                saferoute.crime_datasets(dataset_id)
                ON DELETE CASCADE,
            record_number INTEGER NOT NULL,
            region TEXT NOT NULL,
            area_name TEXT NOT NULL,
            spatial_resolution TEXT NOT NULL,
            geom public.geometry(MultiPolygon, 4326),
            raw_feature JSONB NOT NULL,
            geometry_valid BOOLEAN NOT NULL DEFAULT FALSE,
            validation_reason TEXT,
            historical_boundary_verified BOOLEAN NOT NULL DEFAULT FALSE,
            scoring_eligible BOOLEAN NOT NULL DEFAULT FALSE,
            PRIMARY KEY (dataset_id, record_number),
            CHECK (
                NOT scoring_eligible OR (
                    geometry_valid
                    AND historical_boundary_verified
                    AND geom IS NOT NULL
                )
            )
        )
    ''')

    op.execute('''
        CREATE INDEX ix_police_jurisdictions_geom
        ON saferoute.police_jurisdictions
        USING GIST (geom)
    ''')

    op.execute('''
        CREATE VIEW saferoute.crime_observation_summary AS
        SELECT
            region,
            parent_area,
            area_name,
            spatial_resolution,
            reporting_year,
            crime_category,
            COUNT(*) AS observation_count,
            MIN(registered_cases) AS minimum_reported_count,
            MAX(registered_cases) AS maximum_reported_count,
            CASE
                WHEN MIN(registered_cases) = MAX(registered_cases)
                THEN MIN(registered_cases)
                ELSE NULL
            END AS agreed_count,
            COUNT(DISTINCT registered_cases) > 1 AS count_conflict
        FROM saferoute.crime_statistics
        GROUP BY
            region,
            parent_area,
            area_name,
            spatial_resolution,
            reporting_year,
            crime_category
    ''')


def downgrade():

    op.execute(
        "DROP VIEW saferoute.crime_observation_summary"
    )

    op.execute(
        "DROP TABLE saferoute.police_jurisdictions"
    )

    op.execute(
        "DROP TABLE saferoute.crime_statistics"
    )

    op.execute(
        "DROP TABLE saferoute.crime_datasets"
    )
