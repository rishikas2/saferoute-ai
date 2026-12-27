from sqlalchemy import (
    Table, Column, String, Text,
    DateTime, ForeignKey, Index, func
)

from sqlalchemy.dialects.postgresql import JSONB
from geoalchemy2 import Geography

from app.core.database import Base


road_datasets = Table(
    "road_datasets",
    Base.metadata,

    Column("region", String(100), primary_key=True),
    Column("bounds", JSONB, nullable=False),
    Column("source_sha256", String(64), nullable=False),
    Column("processed_sha256", String(64), nullable=False),

    Column(
        "imported_at",
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    ),

    schema="saferoute"
)


road_features = Table(
    "road_features",
    Base.metadata,

    Column(
        "region",
        String(100),
        ForeignKey(
            "saferoute.road_datasets.region",
            ondelete="CASCADE"
        ),
        primary_key=True
    ),

    Column("osm_id", String(50), primary_key=True),
    Column("category", String(50), nullable=False),
    Column("name", Text),
    Column("tags", JSONB, nullable=False),

    Column(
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


road_feature_rejections = Table(
    "road_feature_rejections",
    Base.metadata,

    Column(
        "region",
        String(100),
        ForeignKey(
            "saferoute.road_datasets.region",
            ondelete="CASCADE"
        ),
        primary_key=True
    ),

    Column("osm_id", String(50), primary_key=True),
    Column("reason", Text, nullable=False),
    Column("record", JSONB, nullable=False),

    schema="saferoute"
)


Index(
    "ix_road_features_geog",
    road_features.c.geog,
    postgresql_using="gist"
)

Index(
    "ix_road_features_category",
    road_features.c.category
)
