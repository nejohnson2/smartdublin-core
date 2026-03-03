from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class MetadataRecord(db.Model):
    __tablename__ = "metadata_record"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    # Image storage
    image_filename = db.Column(db.String(255), nullable=False)
    image_original_name = db.Column(db.String(255), nullable=False)
    image_mime_type = db.Column(db.String(100), nullable=True)

    # Dublin Core elements (all 15)
    dc_title = db.Column(db.Text, nullable=True)
    dc_creator = db.Column(db.Text, nullable=True)
    dc_subject = db.Column(db.Text, nullable=True)
    dc_description = db.Column(db.Text, nullable=True)
    dc_publisher = db.Column(db.Text, nullable=True)
    dc_contributor = db.Column(db.Text, nullable=True)
    dc_date = db.Column(db.Text, nullable=True)
    dc_type = db.Column(db.Text, nullable=True)
    dc_format = db.Column(db.Text, nullable=True)
    dc_identifier = db.Column(db.Text, nullable=True)
    dc_source = db.Column(db.Text, nullable=True)
    dc_language = db.Column(db.Text, nullable=True)
    dc_relation = db.Column(db.Text, nullable=True)
    dc_coverage = db.Column(db.Text, nullable=True)
    dc_rights = db.Column(db.Text, nullable=True)

    # LLM provenance
    llm_provider = db.Column(db.String(50), nullable=True)
    llm_model = db.Column(db.String(100), nullable=True)
    llm_raw_response = db.Column(db.Text, nullable=True)

    def __getitem__(self, key):
        return getattr(self, key, None)

    # Timestamps
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
