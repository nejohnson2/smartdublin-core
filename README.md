# Metadata Enhancer

A web application that uses vision-capable LLMs to automatically generate [Dublin Core](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/) metadata for uploaded images. Built for librarians and digital archivists who need to catalog image collections efficiently while retaining full editorial control over the generated metadata.

## Features

- **AI-powered metadata generation** — Upload an image and get all 15 Dublin Core elements generated automatically using a vision LLM
- **Dual LLM support** — Use a local [Ollama](https://ollama.com/) instance (free, private) or the [OpenAI API](https://platform.openai.com/) (GPT-4o)
- **Full editorial control** — Review, edit, and correct every field before saving
- **Regenerate on demand** — Not satisfied with the results? Regenerate metadata with one click
- **Browse and search** — Search saved records across title, subject, creator, and description
- **LLM provenance tracking** — Every record stores which model generated the metadata and the raw response for auditing

## Dublin Core Elements

All 15 elements from the [Dublin Core Metadata Element Set (DCMES)](https://www.dublincore.org/specifications/dublin-core/dces/) are supported:

| Element | Description | Input Type |
|---------|-------------|------------|
| **Title** | A name given to the resource | Text |
| **Creator** | Entity primarily responsible for making the resource | Text |
| **Subject** | Topic of the resource (semicolon-separated keywords) | Textarea |
| **Description** | An account of the resource | Textarea |
| **Publisher** | Entity responsible for making the resource available | Text |
| **Contributor** | Other contributing entities | Text |
| **Date** | Point or period of time (YYYY-MM-DD) | Text |
| **Type** | Nature or genre ([DCMI Type Vocabulary](https://www.dublincore.org/specifications/dublin-core/dcmi-type-vocabulary/)) | Text |
| **Format** | File format (MIME type, e.g., `image/jpeg`) | Text |
| **Identifier** | Unambiguous reference (URL, ISBN, catalog number) | Text |
| **Source** | Related resource from which this derives | Textarea |
| **Language** | Language of the resource (ISO 639-1 code) | Text |
| **Relation** | A related resource | Textarea |
| **Coverage** | Spatial or temporal topic (place names, time periods) | Textarea |
| **Rights** | Rights held in and over the resource | Textarea |

## Quick Start

### Prerequisites

- Python 3.11+
- [Ollama](https://ollama.com/) installed and running (if using local LLM)
- A vision-capable model pulled in Ollama

### Setup

```bash
# Clone the repository
git clone <repo-url>
cd metadata-enhancer

# Create virtual environment and install dependencies
make setup

# Pull a vision model for Ollama
ollama pull llama3.2-vision

# Create your .env configuration
cp .env.example .env
# Edit .env with your settings (see Configuration below)

# Run the application
make run
```

Open [http://localhost:5000](http://localhost:5000) in your browser.

### Makefile Targets

| Target | Description |
|--------|-------------|
| `make setup` | Create `.venv/`, install dependencies, create `uploads/` directory |
| `make run` | Start the application (production mode, port 5000) |
| `make dev` | Start with Flask debug mode (auto-reload on code changes) |
| `make clean` | Remove `instance/`, `uploads/`, and `__pycache__/` |

## Configuration

All configuration is managed through environment variables in a `.env` file. Copy `.env.example` to `.env` and edit as needed:

```bash
# Flask secret key (change this to a random string)
SECRET_KEY=change-me-to-a-random-string

# LLM Provider: "ollama" or "openai"
LLM_PROVIDER=ollama

# --- Ollama settings (used when LLM_PROVIDER=ollama) ---
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2-vision

# --- OpenAI settings (used when LLM_PROVIDER=openai) ---
OPENAI_API_KEY=your-openai-api-key-here
OPENAI_MODEL=gpt-4o

# --- Optional ---
# MAX_UPLOAD_SIZE_MB=16
# DATABASE_URL=sqlite:///metadata.db
```

### Supported Vision Models

**Ollama (local):**
- `llama3.2-vision` (recommended, ~7.8 GB)
- `llava`

**OpenAI:**
- `gpt-4o` (recommended)
- `gpt-4o-mini`

To switch between providers, change `LLM_PROVIDER` in `.env` and restart the app.

## Usage

### 1. Upload an Image

Navigate to the home page and upload an image via drag-and-drop or the file picker. Supported formats: **PNG, JPG, JPEG, GIF, TIFF, BMP, WebP** (max 16 MB by default).

Click **Generate Metadata** to send the image to the configured LLM. Processing time varies:
- **Ollama (local):** 15–60 seconds depending on model and hardware
- **OpenAI API:** 3–10 seconds

### 2. Review and Edit Metadata

After generation, you'll see an editable form with all 15 Dublin Core fields pre-populated. Each field includes:
- The Dublin Core element name and definition
- Placeholder text with formatting guidance
- The LLM-generated value (or empty if the model couldn't determine one)

Edit any field as needed. The image is displayed alongside the form for reference.

Use **Regenerate Metadata** to re-run the LLM if the initial results are unsatisfactory.

### 3. Save the Record

Click **Save Metadata** to persist the image and metadata to the database. You'll be redirected to a read-only detail view showing all metadata fields.

### 4. Browse and Search

The **Browse** page lists all saved records in a card grid with image thumbnails. Use the search bar to filter records by title, subject, creator, description, or original filename.

Pagination is provided for collections with more than 20 records.

## Architecture

### Project Structure

```
metadata-enhancer/
├── app.py                  # Flask application and routes
├── config.py               # Configuration from .env
├── models.py               # SQLAlchemy database model
├── llm.py                  # LLM provider abstraction layer
├── dublin_core.py          # Dublin Core definitions, prompt, and parser
├── requirements.txt        # Pinned Python dependencies
├── Makefile                # Setup, run, and dev targets
├── .env.example            # Configuration template
├── .gitignore
├── templates/
│   ├── base.html           # Layout shell (Pico CSS, nav, flash messages)
│   ├── index.html          # Upload page with drag-and-drop
│   ├── review.html         # Metadata edit form
│   ├── browse.html         # Record listing with search
│   └── detail.html         # Single record detail view
├── static/
│   ├── css/style.css       # Custom styles
│   └── js/upload.js        # Drag-and-drop and loading UX
├── uploads/                # Stored image files (gitignored)
└── instance/               # SQLite database (gitignored)
```

### Key Design Decisions

**LLM Provider Abstraction** — An abstract `LLMProvider` base class with `OllamaProvider` and `OpenAIProvider` implementations. A factory function (`get_provider`) returns the configured provider based on `.env` settings. Adding a new provider requires implementing a single `generate_metadata()` method.

**Multi-tier Response Parsing** — LLM responses are parsed using a 4-tier fallback strategy to handle inconsistent formatting:
1. Direct JSON parsing
2. JSON extraction from markdown code fences
3. JSON extraction between first `{` and last `}`
4. Regex-based key-value extraction

**Image Preprocessing** — Images are resized to a maximum of 1024px on the longest side and converted to JPEG before sending to the LLM. This reduces payload size and speeds up processing without sacrificing metadata quality. The original full-resolution image is stored on disk.

**LLM Provenance** — Every record stores the provider name, model name, and raw LLM response. This supports auditability and debugging when metadata quality is in question.

### Database Schema

A single `metadata_record` table stores image metadata:

| Column | Type | Description |
|--------|------|-------------|
| `id` | Integer (PK) | Auto-incrementing record ID |
| `image_filename` | String | UUID-based filename on disk |
| `image_original_name` | String | User's original filename |
| `image_mime_type` | String | MIME type of the image |
| `dc_title` ... `dc_rights` | Text | All 15 Dublin Core elements |
| `llm_provider` | String | Provider used (`ollama` or `openai`) |
| `llm_model` | String | Model name (e.g., `llama3.2-vision`, `gpt-4o`) |
| `llm_raw_response` | Text | Raw LLM output for auditing |
| `created_at` | DateTime | Record creation timestamp (UTC) |
| `updated_at` | DateTime | Last modification timestamp (UTC) |

Multi-valued Dublin Core fields (e.g., Subject with multiple keywords) are stored as semicolon-delimited strings.

### Routes

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Upload page |
| `POST` | `/upload` | Process image upload and generate metadata |
| `GET` | `/review/<id>` | Review/edit metadata form |
| `POST` | `/save/<id>` | Save edited metadata |
| `GET` | `/detail/<id>` | Read-only record view |
| `POST` | `/delete/<id>` | Delete record and image |
| `POST` | `/regenerate/<id>` | Re-generate metadata with LLM |
| `GET` | `/browse` | Browse/search all records |
| `GET` | `/uploads/<filename>` | Serve stored images |

## Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| Flask | 3.1.0 | Web framework |
| Flask-SQLAlchemy | 3.1.1 | SQLAlchemy integration for Flask |
| SQLAlchemy | 2.0.36 | Database ORM |
| python-dotenv | 1.0.1 | Environment variable loading from `.env` |
| requests | 2.32.3 | HTTP client for Ollama API |
| openai | 1.59.3 | OpenAI API client |
| Pillow | 11.1.0 | Image processing (resize, format conversion) |
| tqdm | 4.67.1 | Progress bars for batch operations |

## Troubleshooting

### Ollama returns 404

Make sure Ollama is running and the vision model is pulled:

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Pull the vision model
ollama pull llama3.2-vision
```

### LLM metadata generation failed

Check the Flask console output for the full error traceback. Common causes:
- **Ollama not running** — Start Ollama with `ollama serve`
- **Model not found** — Pull the model specified in `OLLAMA_MODEL`
- **OpenAI API key invalid** — Verify `OPENAI_API_KEY` in `.env`
- **Timeout** — Large images or slow models may exceed the 120-second timeout

If generation fails, the record is still created with empty metadata fields. You can fill them in manually or click **Regenerate Metadata** after resolving the issue.

### Image upload rejected

Supported formats: PNG, JPG, JPEG, GIF, TIFF, BMP, WebP. Maximum file size is 16 MB by default (configurable via `MAX_UPLOAD_SIZE_MB` in `.env`).

## License

This project is provided as-is for educational and research purposes.
