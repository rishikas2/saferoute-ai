from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():

    op.execute("""
        CREATE TABLE saferoute.road_datasets (
            region VARCHAR(100) PRIMARY KEY,
            bounds JSONB NOT NULL,
            source_sha256 VARCHAR(64) NOT NULL,
            processed_sha256 VARCHAR(64) NOT NULL,
            imported_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    op.execute("""
        CREATE TABLE saferoute.road_features (
            region VARCHAR(100) NOT NULL
                REFERENCES saferoute.road_datasets(region)
                ON DELETE CASCADE,

            osm_id VARCHAR(50) NOT NULL,
            category VARCHAR(50) NOT NULL,
            name TEXT,
            tags JSONB NOT NULL,
            geog geography(Geometry, 4326) NOT NULL,

            PRIMARY KEY (region, osm_id)
        )
    """)

    op.execute("""
        CREATE TABLE saferoute.road_feature_rejections (
            region VARCHAR(100) NOT NULL
                REFERENCES saferoute.road_datasets(region)
                ON DELETE CASCADE,

            osm_id VARCHAR(50) NOT NULL,
            reason TEXT NOT NULL,
            record JSONB NOT NULL,

            PRIMARY KEY (region, osm_id)
        )
    """)

    op.execute("""
        CREATE INDEX ix_road_features_geog
        ON saferoute.road_features
        USING GIST (geog)
    """)

    op.execute("""
        CREATE INDEX ix_road_features_category
        ON saferoute.road_features (category)
    """)


def downgrade():

    op.execute(
        "DROP TABLE saferoute.road_feature_rejections"
    )

    op.execute(
        "DROP TABLE saferoute.road_features"
    )

    op.execute(
        "DROP TABLE saferoute.road_datasets"
    )
