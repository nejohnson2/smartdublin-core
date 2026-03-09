"""Dublin Core element definitions, LLM prompt template, and response parsing."""

import json
import logging
import re

logger = logging.getLogger(__name__)

# All 15 Dublin Core Metadata Element Set (DCMES) elements
DC_ELEMENTS = [
    {
        "field": "dc_title",
        "label": "Title",
        "key": "title",
        "description": "A name given to the resource.",
        "guidance": "A formal title for this image.",
        "input_type": "text",
    },
    {
        "field": "dc_creator",
        "label": "Creator",
        "key": "creator",
        "description": "An entity primarily responsible for making the resource.",
        "guidance": "Person or organization. Use 'Lastname, Firstname' format.",
        "input_type": "text",
    },
    {
        "field": "dc_subject",
        "label": "Subject",
        "key": "subject",
        "description": "The topic of the resource.",
        "guidance": "Keywords or phrases; separate multiple subjects with semicolons.",
        "input_type": "textarea",
    },
    {
        "field": "dc_description",
        "label": "Description",
        "key": "description",
        "description": "An account of the resource.",
        "guidance": "A detailed description of what the image depicts.",
        "input_type": "textarea",
    },
    {
        "field": "dc_publisher",
        "label": "Publisher",
        "key": "publisher",
        "description": "An entity responsible for making the resource available.",
        "guidance": "Organization or service that published the image.",
        "input_type": "text",
    },
    {
        "field": "dc_contributor",
        "label": "Contributor",
        "key": "contributor",
        "description": "An entity responsible for making contributions to the resource.",
        "guidance": "Other entities that contributed (separate multiples with semicolons).",
        "input_type": "text",
    },
    {
        "field": "dc_date",
        "label": "Date",
        "key": "date",
        "description": "A point or period of time associated with the resource.",
        "guidance": "Use YYYY-MM-DD format when possible.",
        "input_type": "text",
    },
    {
        "field": "dc_type",
        "label": "Type",
        "key": "type",
        "description": "The nature or genre of the resource.",
        "guidance": "DCMI Type: Image, StillImage, Text, Sound, Dataset, etc.",
        "input_type": "text",
    },
    {
        "field": "dc_format",
        "label": "Format",
        "key": "format",
        "description": "The file format, physical medium, or dimensions of the resource.",
        "guidance": "MIME type, e.g., 'image/jpeg', 'image/png'.",
        "input_type": "text",
    },
    {
        "field": "dc_identifier",
        "label": "Identifier",
        "key": "identifier",
        "description": "An unambiguous reference to the resource within a given context.",
        "guidance": "URL, ISBN, DOI, catalog number, or other unique identifier.",
        "input_type": "text",
    },
    {
        "field": "dc_source",
        "label": "Source",
        "key": "source",
        "description": "A related resource from which the described resource is derived.",
        "guidance": "The resource from which this image derives.",
        "input_type": "textarea",
    },
    {
        "field": "dc_language",
        "label": "Language",
        "key": "language",
        "description": "A language of the resource.",
        "guidance": "ISO 639-1 code (e.g., 'en', 'fr'), or null if no text present.",
        "input_type": "text",
    },
    {
        "field": "dc_relation",
        "label": "Relation",
        "key": "relation",
        "description": "A related resource.",
        "guidance": "References to related resources (URL, title, identifier).",
        "input_type": "textarea",
    },
    {
        "field": "dc_coverage",
        "label": "Coverage",
        "key": "coverage",
        "description": "The spatial or temporal topic of the resource.",
        "guidance": "Place names for spatial; time periods for temporal coverage.",
        "input_type": "textarea",
    },
    {
        "field": "dc_rights",
        "label": "Rights",
        "key": "rights",
        "description": "Information about rights held in and over the resource.",
        "guidance": "Copyright, license, or access rights information.",
        "input_type": "textarea",
    },
]

# Map JSON key -> db field name for quick lookup
KEY_TO_FIELD = {elem["key"]: elem["field"] for elem in DC_ELEMENTS}
FIELD_TO_KEY = {elem["field"]: elem["key"] for elem in DC_ELEMENTS}
ALL_FIELDS = [elem["field"] for elem in DC_ELEMENTS]

# The prompt sent to the LLM alongside the image
METADATA_PROMPT = """You are a professional librarian and metadata specialist. Analyze the provided image and generate Dublin Core metadata for cataloging purposes.

Return your response as a JSON object with exactly these 15 keys. For each field, provide the most appropriate value based on what you observe in the image. If you cannot determine a value for a field, use null.

{
  "title": "A descriptive title for this image",
  "creator": "The entity that created this image (if identifiable), using 'Lastname, Firstname' format",
  "subject": "Keywords or phrases describing the topic; separate multiple subjects with semicolons",
  "description": "A detailed description of what the image depicts, written in complete sentences as detailed as possible.",
  "publisher": "The entity that made this image available (if identifiable), otherwise null",
  "contributor": "Other entities that contributed to this image (if identifiable), otherwise null",
  "date": "The date associated with this image in YYYY-MM-DD format if determinable, otherwise your best estimate or null",
  "type": "The DCMI Type. One of: Image, StillImage, MovingImage, Text, Sound, Dataset, Collection, Event, InteractiveResource, PhysicalObject, Service, Software. Most likely 'StillImage' or 'Image'",
  "format": "The digital format, e.g., 'image/jpeg', 'image/png'",
  "identifier": "A unique identifier if visible (URL, ISBN, catalog number), otherwise null",
  "source": "The source from which this image derives, if identifiable, otherwise null",
  "language": "The language of any text in the image using ISO 639-1 codes (e.g., 'en'), or null if no text",
  "relation": "Related resources if identifiable, otherwise null",
  "coverage": "Spatial or temporal coverage. For spatial: place names. For temporal: time periods. Null if not determinable",
  "rights": "Rights or license information if determinable, otherwise 'Rights status unknown'"
}

IMPORTANT: Return ONLY the JSON object, with no additional text, explanation, or markdown formatting."""


def parse_llm_response(raw_text: str) -> dict:
    """Parse the LLM's raw response into a dict keyed by dc_* field names.

    Attempts parsing in order:
    1. Direct JSON parsing
    2. Extract JSON from markdown code fences
    3. Extract JSON between first { and last }
    4. Regex-based key-value extraction

    Returns a dict with all 15 DC field keys, None for missing values.
    """
    result = {field: None for field in ALL_FIELDS}

    if not raw_text or not raw_text.strip():
        logger.warning("Empty LLM response received")
        return result

    parsed = None

    # Tier 1: Direct JSON parse
    try:
        parsed = json.loads(raw_text.strip())
        logger.debug("Parsed LLM response via direct JSON")
    except json.JSONDecodeError:
        pass

    # Tier 2: Extract from markdown code fences
    if parsed is None:
        fence_match = re.search(
            r"```(?:json)?\s*\n?(.*?)\n?\s*```", raw_text, re.DOTALL
        )
        if fence_match:
            try:
                parsed = json.loads(fence_match.group(1).strip())
                logger.debug("Parsed LLM response via code fence extraction")
            except json.JSONDecodeError:
                pass

    # Tier 3: Extract between first { and last }
    if parsed is None:
        brace_start = raw_text.find("{")
        brace_end = raw_text.rfind("}")
        if brace_start != -1 and brace_end > brace_start:
            try:
                parsed = json.loads(raw_text[brace_start : brace_end + 1])
                logger.debug("Parsed LLM response via brace extraction")
            except json.JSONDecodeError:
                pass

    # Tier 4: Regex fallback for key-value pairs
    if parsed is None:
        logger.warning(
            "JSON parsing failed, falling back to regex extraction. "
            "Raw text: %s",
            raw_text[:500],
        )
        for key, field in KEY_TO_FIELD.items():
            pattern = rf'["\']?{re.escape(key)}["\']?\s*:\s*"([^"]*)"'
            match = re.search(pattern, raw_text, re.IGNORECASE)
            if match:
                value = match.group(1).strip()
                if value and value.lower() != "null":
                    result[field] = value
        return result

    # Map parsed JSON keys to db field names
    if isinstance(parsed, dict):
        for key, value in parsed.items():
            field = KEY_TO_FIELD.get(key.lower())
            if field and value is not None:
                result[field] = str(value).strip()
                if result[field].lower() == "null":
                    result[field] = None

    return result


def validate_dc_metadata(metadata: dict) -> tuple[dict, list[str]]:
    """Validate and clean parsed metadata.

    Returns (cleaned_dict, warnings_list).
    """
    cleaned = {}
    warnings = []

    for elem in DC_ELEMENTS:
        field = elem["field"]
        value = metadata.get(field)

        if value is not None:
            value = value.strip()
            if not value:
                value = None

        cleaned[field] = value

    if not cleaned.get("dc_title"):
        warnings.append("Title is empty — consider adding a descriptive title.")
    if not cleaned.get("dc_description"):
        warnings.append("Description is empty — consider adding a description.")

    return cleaned, warnings
