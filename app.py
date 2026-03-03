"""Metadata Enhancer — Flask application for LLM-powered Dublin Core metadata generation."""

import logging
import os
import uuid

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from werkzeug.utils import secure_filename

from config import Config
from dublin_core import ALL_FIELDS, DC_ELEMENTS, validate_dc_metadata
from llm import get_provider
from models import MetadataRecord, db

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Ensure upload directory exists
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # Initialize database
    db.init_app(app)
    with app.app_context():
        db.create_all()

    return app


app = create_app()


def allowed_file(filename: str) -> bool:
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS
    )


def get_mime_type(filename: str) -> str:
    ext = filename.rsplit(".", 1)[1].lower()
    mime_map = {
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "gif": "image/gif",
        "tiff": "image/tiff",
        "bmp": "image/bmp",
        "webp": "image/webp",
    }
    return mime_map.get(ext, "application/octet-stream")


# --- Routes ---


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    if "image" not in request.files:
        flash("No file selected.", "error")
        return redirect(url_for("index"))

    file = request.files["image"]
    if file.filename == "":
        flash("No file selected.", "error")
        return redirect(url_for("index"))

    if not allowed_file(file.filename):
        flash(
            "Unsupported file type. Please upload an image "
            "(PNG, JPG, GIF, TIFF, BMP, or WebP).",
            "error",
        )
        return redirect(url_for("index"))

    # Save file with UUID name
    original_name = secure_filename(file.filename)
    ext = original_name.rsplit(".", 1)[1].lower()
    unique_filename = f"{uuid.uuid4().hex}.{ext}"
    file_path = os.path.join(app.config["UPLOAD_FOLDER"], unique_filename)
    file.save(file_path)

    mime_type = get_mime_type(original_name)
    logger.info("Uploaded file: %s -> %s", original_name, unique_filename)

    # Call LLM for metadata generation
    raw_response = ""
    metadata = {field: None for field in ALL_FIELDS}
    llm_provider_name = ""
    llm_model_name = ""

    try:
        provider = get_provider(app.config)
        llm_provider_name = provider.provider_name
        llm_model_name = provider.model_name
        raw_response, metadata = provider.generate_metadata(file_path)

        # Override format with actual MIME type
        metadata["dc_format"] = mime_type

        _, warnings = validate_dc_metadata(metadata)
        for warning in warnings:
            flash(warning, "warning")

    except Exception as e:
        logger.exception("LLM metadata generation failed")
        flash(
            f"Metadata generation failed: {e}. "
            "You can fill in the fields manually.",
            "error",
        )

    # Create database record
    record = MetadataRecord(
        image_filename=unique_filename,
        image_original_name=original_name,
        image_mime_type=mime_type,
        llm_provider=llm_provider_name,
        llm_model=llm_model_name,
        llm_raw_response=raw_response,
        **metadata,
    )
    db.session.add(record)
    db.session.commit()

    logger.info("Created record #%d for %s", record.id, original_name)
    return redirect(url_for("review", record_id=record.id))


@app.route("/review/<int:record_id>")
def review(record_id):
    record = db.get_or_404(MetadataRecord, record_id)
    return render_template("review.html", record=record, dc_elements=DC_ELEMENTS)


@app.route("/save/<int:record_id>", methods=["POST"])
def save(record_id):
    record = db.get_or_404(MetadataRecord, record_id)

    for elem in DC_ELEMENTS:
        field = elem["field"]
        value = request.form.get(field, "").strip() or None
        setattr(record, field, value)

    db.session.commit()
    logger.info("Updated record #%d", record.id)
    flash("Metadata saved successfully.", "success")
    return redirect(url_for("detail", record_id=record.id))


@app.route("/detail/<int:record_id>")
def detail(record_id):
    record = db.get_or_404(MetadataRecord, record_id)
    return render_template("detail.html", record=record, dc_elements=DC_ELEMENTS)


@app.route("/delete/<int:record_id>", methods=["POST"])
def delete(record_id):
    record = db.get_or_404(MetadataRecord, record_id)

    # Delete image file
    file_path = os.path.join(app.config["UPLOAD_FOLDER"], record.image_filename)
    if os.path.exists(file_path):
        os.remove(file_path)

    db.session.delete(record)
    db.session.commit()
    logger.info("Deleted record #%d", record_id)
    flash("Record deleted.", "success")
    return redirect(url_for("browse"))


@app.route("/regenerate/<int:record_id>", methods=["POST"])
def regenerate(record_id):
    record = db.get_or_404(MetadataRecord, record_id)
    file_path = os.path.join(app.config["UPLOAD_FOLDER"], record.image_filename)

    if not os.path.exists(file_path):
        flash("Image file not found. Cannot regenerate metadata.", "error")
        return redirect(url_for("review", record_id=record.id))

    try:
        provider = get_provider(app.config)
        raw_response, metadata = provider.generate_metadata(file_path)

        # Override format with actual MIME type
        metadata["dc_format"] = record.image_mime_type

        record.llm_provider = provider.provider_name
        record.llm_model = provider.model_name
        record.llm_raw_response = raw_response

        for field in ALL_FIELDS:
            setattr(record, field, metadata.get(field))

        db.session.commit()
        logger.info("Regenerated metadata for record #%d", record.id)
        flash("Metadata regenerated successfully.", "success")

    except Exception as e:
        logger.exception("Metadata regeneration failed")
        flash(f"Regeneration failed: {e}", "error")

    return redirect(url_for("review", record_id=record.id))


@app.route("/browse")
def browse():
    query = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)
    per_page = 20

    if query:
        search = f"%{query}%"
        records = MetadataRecord.query.filter(
            db.or_(
                MetadataRecord.dc_title.ilike(search),
                MetadataRecord.dc_subject.ilike(search),
                MetadataRecord.dc_description.ilike(search),
                MetadataRecord.dc_creator.ilike(search),
                MetadataRecord.image_original_name.ilike(search),
            )
        ).order_by(MetadataRecord.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
    else:
        records = MetadataRecord.query.order_by(
            MetadataRecord.created_at.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)

    return render_template("browse.html", records=records, query=query)


@app.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
