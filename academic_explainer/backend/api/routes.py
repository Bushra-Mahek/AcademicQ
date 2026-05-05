"""FastAPI routes."""

import asyncio
import logging
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from backend.services.audio_service import generate_audio
from backend.services.image_service import generate_image
from backend.services.llm_service import process_paragraph
from backend.utils.cache import get_cached, set_cached

logger = logging.getLogger(__name__)
router = APIRouter()


class GenerateRequest(BaseModel):
    text: str = Field(..., min_length=50, description="Academic paragraph to process")
    seed: int | None = Field(None, description="Optional seed for reproducible images")


class GenerateResponse(BaseModel):
    summary: list[str]
    image_path: str
    audio_path: str
    cached: bool = False


def _output_dir(subdir: str) -> str:
    base = os.getenv("OUTPUT_DIR", "outputs")
    path = os.path.join(base, subdir)
    Path(path).mkdir(parents=True, exist_ok=True)
    return path


@router.post("/generate", response_model=GenerateResponse)
async def generate(req: GenerateRequest):
    # Check cache
    cached = get_cached(req.text)
    if cached:
        # Validate that the cached files still exist on disk
        if Path(cached["image_path"]).exists() and Path(cached["audio_path"]).exists():
            return GenerateResponse(**cached, cached=True)
        logger.info("Cached paths no longer exist; regenerating.")

    try:
        llm_result = await process_paragraph(req.text)
    except Exception as e:
        logger.exception("LLM processing failed")
        raise HTTPException(status_code=500, detail=f"LLM error: {e}")

    seed = req.seed if req.seed is not None else int(os.getenv("IMAGE_SEED", "0")) or None

    # Run image and audio generation concurrently
    try:
        image_task = asyncio.to_thread(
            generate_image,
            llm_result.image_prompt,
            _output_dir("images"),
            seed,
        )
        audio_task = generate_audio(
            llm_result.bullet_1,
            llm_result.bullet_2,
            llm_result.bullet_3,
            _output_dir("audio"),
        )
        image_path, audio_path = await asyncio.gather(image_task, audio_task)
    except Exception as e:
        logger.exception("Media generation failed")
        raise HTTPException(status_code=500, detail=f"Media generation error: {e}")

    summary = [llm_result.bullet_1, llm_result.bullet_2, llm_result.bullet_3]
    result = {
        "summary": summary,
        "image_path": image_path,
        "audio_path": audio_path,
    }
    set_cached(req.text, result)
    return GenerateResponse(**result)


@router.get("/file/image/{filename}")
async def serve_image(filename: str):
    path = os.path.join(_output_dir("images"), filename)
    if not Path(path).exists():
        raise HTTPException(status_code=404, detail="Image not found")
    return FileResponse(path, media_type="image/png")


@router.get("/file/audio/{filename}")
async def serve_audio(filename: str):
    path = os.path.join(_output_dir("audio"), filename)
    if not Path(path).exists():
        raise HTTPException(status_code=404, detail="Audio not found")
    media_type = "audio/wav" if Path(path).suffix.lower() == ".wav" else "audio/mpeg"
    return FileResponse(path, media_type=media_type)
