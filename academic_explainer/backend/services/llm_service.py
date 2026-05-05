"""LLM service: summarization + image prompt generation via Gemini."""

import json
import logging
import os
import re

import httpx
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class LLMOutput(BaseModel):
    bullet_1: str = Field(description="First key point (one sentence)")
    bullet_2: str = Field(description="Second key point (one sentence)")
    bullet_3: str = Field(description="Third key point (one sentence)")
    image_prompt: str = Field(
        description="Vivid, specific image generation prompt describing a scene that visualises the academic content"
    )


GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "{model}:generateContent"
)


def _strip_json_fence(text: str) -> str:
    match = re.search(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.DOTALL)
    return match.group(1).strip() if match else text.strip()


def _gemini_prompt(paragraph: str) -> str:
    return f"""You are an expert academic tutor and visual communicator.

Given the academic paragraph below:
1. Distill it into exactly 3 concise, distinct bullet points.
2. Create a vivid image generation prompt, 60-80 words, that visually represents the core concept.

Return only valid JSON with exactly these keys:
{{
  "bullet_1": "one sentence",
  "bullet_2": "one sentence",
  "bullet_3": "one sentence",
  "image_prompt": "60-80 word visual prompt"
}}

Academic paragraph:
---
{paragraph}
---"""


async def process_paragraph(paragraph: str) -> LLMOutput:
    """Run the paragraph through Gemini and return structured output."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not set")

    primary_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    fallback_models = [
        model.strip()
        for model in os.getenv("GEMINI_FALLBACK_MODELS", "gemini-2.0-flash").split(",")
        if model.strip()
    ]
    models = [primary_model, *[model for model in fallback_models if model != primary_model]]
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": _gemini_prompt(paragraph)}],
            }
        ],
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 2048,
            "responseMimeType": "application/json",
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }
    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }

    response = None
    async with httpx.AsyncClient(timeout=90) as client:
        for model in models:
            url = GEMINI_URL.format(model=model)
            logger.info(
                "Running Gemini model %s on paragraph (%d chars)",
                model,
                len(paragraph),
            )
            response = await client.post(url, headers=headers, json=payload)
            if response.status_code not in {429} and response.status_code < 500:
                response.raise_for_status()
                break
            logger.warning(
                "Gemini model %s returned %s: %s; trying fallback if available",
                model,
                response.status_code,
                response.text[:300],
            )
        else:
            assert response is not None
            response.raise_for_status()

    data = response.json()
    try:
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(_strip_json_fence(text))
        result = LLMOutput.model_validate(parsed)
    except (KeyError, IndexError, json.JSONDecodeError, ValueError) as exc:
        logger.exception("Unexpected Gemini response: %s", data)
        raise RuntimeError("Gemini returned an invalid response") from exc

    logger.info("Gemini completed. Image prompt: %s", result.image_prompt[:60])
    return result
