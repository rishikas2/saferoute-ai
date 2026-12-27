
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


import sqlalchemy as sa

from sqlalchemy.dialects.postgresql import JSONB
from geoalchemy2 import Geography


def define_activity_tables(metadata):

    datasets = sa.Table(
        "activity_datasets",
        metadata,

        sa.Column(
            "region", sa.String(100),
            primary_key=True
        ),

        sa.Column(
            "bounds", JSONB,
            nullable=False
        ),

        sa.Column(
            "source_sha256", sa.String(64),
            nullable=False
        ),

        sa.Column(
            "processed_sha256", sa.String(64),
            nullable=False
        ),

        sa.Column(
            "imported_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False
        ),

        schema="saferoute"
    )

    features = sa.Table(
        "activity_features",
        metadata,

        sa.Column(
            "region", sa.String(100),

            sa.ForeignKey(
                "saferoute.activity_datasets.region",
                ondelete="CASCADE"
            ),

            primary_key=True
        ),

        sa.Column(
            "osm_id", sa.String(50),
            primary_key=True
        ),

        sa.Column("name", sa.Text),

        sa.Column(
            "category", sa.String(50),
            nullable=False
        ),

        sa.Column(
            "classification_status", sa.String(30),
            nullable=False
        ),

        sa.Column(
            "classification_flags", JSONB,
            nullable=False
        ),

        sa.Column(
            "tags", JSONB,
            nullable=False
        ),

        sa.Column(
            "geog",
            Geography(
                geometry_type="GEOMETRY",
                srid=4326,
                spatial_index=False
            ),
            nullable=False
        ),

        schema="saferoute"
    )

    sa.Index(
        "ix_activity_features_geog",
        features.c.geog,
        postgresql_using="gist"
    )

    sa.Index(
        "ix_activity_features_category",
        features.c.category
    )

    return datasets, features


def upgrade():

    metadata = sa.MetaData()

    define_activity_tables(metadata)

    metadata.create_all(
        bind=op.get_bind(),
        checkfirst=False
    )


def downgrade():

    op.drop_table(
        "activity_features",
        schema="saferoute"
    )

    op.drop_table(
        "activity_datasets",
        schema="saferoute"
    )
