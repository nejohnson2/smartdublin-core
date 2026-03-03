"""LLM abstraction layer supporting Ollama and OpenAI vision models."""

import base64
import logging
from abc import ABC, abstractmethod
from io import BytesIO

import requests
from openai import OpenAI
from PIL import Image

from dublin_core import METADATA_PROMPT, parse_llm_response

logger = logging.getLogger(__name__)

MAX_IMAGE_DIMENSION = 1024
LLM_TIMEOUT = 120  # seconds


def preprocess_image(image_path: str) -> str:
    """Resize image if needed and return base64-encoded string."""
    with Image.open(image_path) as img:
        # Resize if larger than MAX_IMAGE_DIMENSION on either side
        if max(img.size) > MAX_IMAGE_DIMENSION:
            img.thumbnail(
                (MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION), Image.LANCZOS
            )
            logger.info(
                "Resized image to %dx%d for LLM processing", img.size[0], img.size[1]
            )

        # Convert to RGB if necessary (handles RGBA, palette, etc.)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")

        buffer = BytesIO()
        img.save(buffer, format="JPEG", quality=85)
        return base64.b64encode(buffer.getvalue()).decode("utf-8")


class LLMProvider(ABC):
    """Abstract base class for LLM vision providers."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        ...

    @property
    @abstractmethod
    def model_name(self) -> str:
        ...

    @abstractmethod
    def generate_metadata(self, image_path: str) -> tuple[str, dict]:
        """Send image to LLM and request Dublin Core metadata.

        Returns (raw_response_text, parsed_metadata_dict).
        """
        ...


class OllamaProvider(LLMProvider):
    """Ollama local vision model provider."""

    def __init__(self, base_url: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.model = model

    @property
    def provider_name(self) -> str:
        return "ollama"

    @property
    def model_name(self) -> str:
        return self.model

    def generate_metadata(self, image_path: str) -> tuple[str, dict]:
        image_b64 = preprocess_image(image_path)

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": METADATA_PROMPT,
                    "images": [image_b64],
                }
            ],
            "stream": False,
            "format": "json",
        }

        logger.info("Sending image to Ollama (%s) at %s", self.model, self.base_url)

        response = requests.post(
            f"{self.base_url}/api/chat",
            json=payload,
            timeout=LLM_TIMEOUT,
        )
        response.raise_for_status()

        data = response.json()
        raw_text = data.get("message", {}).get("content", "")

        logger.info("Received Ollama response (%d chars)", len(raw_text))
        logger.debug("Raw Ollama response: %s", raw_text[:1000])

        metadata = parse_llm_response(raw_text)
        return raw_text, metadata


class OpenAIProvider(LLMProvider):
    """OpenAI API vision model provider."""

    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model
        self.client = OpenAI(api_key=api_key)

    @property
    def provider_name(self) -> str:
        return "openai"

    @property
    def model_name(self) -> str:
        return self.model

    def generate_metadata(self, image_path: str) -> tuple[str, dict]:
        image_b64 = preprocess_image(image_path)

        logger.info("Sending image to OpenAI (%s)", self.model)

        response = self.client.chat.completions.create(
            model=self.model,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": METADATA_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_b64}",
                            },
                        },
                    ],
                }
            ],
            timeout=LLM_TIMEOUT,
        )

        raw_text = response.choices[0].message.content or ""

        logger.info("Received OpenAI response (%d chars)", len(raw_text))
        logger.debug("Raw OpenAI response: %s", raw_text[:1000])

        metadata = parse_llm_response(raw_text)
        return raw_text, metadata


def get_provider(config) -> LLMProvider:
    """Factory function: returns the configured LLM provider instance.

    Accepts either a Flask config dict or a Config object.
    """
    provider = config.get("LLM_PROVIDER", "ollama")
    if provider == "openai":
        api_key = config.get("OPENAI_API_KEY", "")
        if not api_key:
            raise ValueError(
                "OPENAI_API_KEY must be set in .env when using OpenAI provider"
            )
        return OpenAIProvider(api_key, config.get("OPENAI_MODEL", "gpt-4o"))
    else:
        return OllamaProvider(
            config.get("OLLAMA_BASE_URL", "http://localhost:11434"),
            config.get("OLLAMA_MODEL", "llama3.2-vision"),
        )
