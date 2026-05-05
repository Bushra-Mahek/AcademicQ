"""Image generation service.

Default mode creates a fast local concept illustration from Gemini's image prompt.
Set IMAGE_BACKEND=stable_diffusion to use the slower local Diffusers pipeline.
"""

import hashlib
import logging
import math
import os
import random
import textwrap
import uuid
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

logger = logging.getLogger(__name__)

_pipeline = None


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _keywords(prompt: str) -> list[str]:
    stop = {
        "about",
        "academic",
        "against",
        "and",
        "are",
        "bright",
        "concept",
        "detailed",
        "from",
        "highly",
        "illustration",
        "into",
        "like",
        "that",
        "the",
        "their",
        "this",
        "through",
        "with",
    }
    words = [
        word.strip(".,;:!?()[]{}\"'").lower()
        for word in prompt.replace("-", " ").split()
    ]
    picks: list[str] = []
    for word in words:
        if len(word) < 5 or word in stop or word in picks:
            continue
        picks.append(word)
        if len(picks) == 6:
            break
    return picks or ["concept", "analysis", "learning", "system"]


def _draw_wrapped(
    draw: ImageDraw.ImageDraw,
    text: str,
    xy: tuple[int, int],
    font: ImageFont.ImageFont,
    fill: tuple[int, int, int],
    width: int,
    line_gap: int = 8,
) -> None:
    x, y = xy
    for line in textwrap.wrap(text, width=width):
        draw.text((x, y), line, font=font, fill=fill)
        y += font.size + line_gap if hasattr(font, "size") else 20


def _local_concept_image(prompt: str, output_dir: str, seed: int | None = None) -> str:
    digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    rng = random.Random(seed if seed is not None else int(digest[:8], 16))
    keywords = _keywords(prompt)

    width, height = 768, 512
    image = Image.new("RGB", (width, height), "#0d0f14")
    draw = ImageDraw.Draw(image)

    palette = [
        (112, 202, 255),
        (200, 169, 110),
        (119, 232, 178),
        (238, 120, 141),
        (176, 146, 255),
    ]

    # Soft procedural background.
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    for _ in range(24):
        cx = rng.randint(-80, width + 80)
        cy = rng.randint(-80, height + 80)
        radius = rng.randint(80, 190)
        color = (*rng.choice(palette), rng.randint(22, 46))
        glow_draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=color)
    glow = glow.filter(ImageFilter.GaussianBlur(34))
    image = Image.alpha_composite(image.convert("RGBA"), glow).convert("RGB")
    draw = ImageDraw.Draw(image)

    # Network-style concept map.
    nodes: list[tuple[int, int, int, tuple[int, int, int]]] = []
    for i in range(18):
        angle = (math.tau * i / 18) + rng.uniform(-0.15, 0.15)
        ring = rng.randint(110, 205)
        x = int(width * 0.48 + math.cos(angle) * ring + rng.randint(-24, 24))
        y = int(height * 0.52 + math.sin(angle) * ring * 0.72 + rng.randint(-20, 20))
        r = rng.randint(5, 13)
        color = rng.choice(palette)
        nodes.append((x, y, r, color))

    for i, (x1, y1, _, c1) in enumerate(nodes):
        for x2, y2, _, _ in nodes[i + 1 :]:
            if rng.random() < 0.16:
                draw.line((x1, y1, x2, y2), fill=(*c1[:3],), width=1)

    for x, y, r, color in nodes:
        draw.ellipse((x - r * 2, y - r * 2, x + r * 2, y + r * 2), fill=(*color, 38))
        draw.ellipse((x - r, y - r, x + r, y + r), fill=color)

    title_font = _font(34, bold=True)
    label_font = _font(18, bold=True)
    body_font = _font(16)
    tiny_font = _font(12)

    draw.rounded_rectangle((34, 32, width - 34, 124), radius=10, fill="#111722", outline="#2a3142")
    draw.text((58, 52), "Generated Study Visual", font=title_font, fill="#e8e4dc")
    draw.text((60, 94), "Gemini prompt interpreted as a concept map", font=tiny_font, fill="#8f98aa")

    chip_x, chip_y = 56, height - 124
    for keyword in keywords[:5]:
        text = keyword.title()
        bbox = draw.textbbox((0, 0), text, font=label_font)
        chip_w = bbox[2] - bbox[0] + 28
        draw.rounded_rectangle(
            (chip_x, chip_y, chip_x + chip_w, chip_y + 38),
            radius=19,
            fill="#151d2a",
            outline=rng.choice(palette),
        )
        draw.text((chip_x + 14, chip_y + 8), text, font=label_font, fill="#f2e8d5")
        chip_x += chip_w + 12
        if chip_x > width - 170:
            chip_x = 56
            chip_y += 48

    caption = " ".join(prompt.split())[:220]
    draw.rounded_rectangle((412, 352, width - 36, height - 36), radius=10, fill="#10151f", outline="#2a3142")
    _draw_wrapped(draw, caption, (434, 374), body_font, (207, 211, 221), width=38, line_gap=6)

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    filepath = os.path.join(output_dir, f"{uuid.uuid4().hex}.png")
    image.save(filepath)
    logger.info("Fast local concept image saved to %s", filepath)
    return filepath


def _load_stable_diffusion_pipeline():
    global _pipeline
    if _pipeline is not None:
        return _pipeline

    import torch
    from diffusers import StableDiffusionPipeline

    model_id = os.getenv("SD_MODEL_ID", "runwayml/stable-diffusion-v1-5")
    logger.info("Loading Stable Diffusion model: %s", model_id)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32

    pipe = StableDiffusionPipeline.from_pretrained(
        model_id,
        torch_dtype=dtype,
        safety_checker=None,
        requires_safety_checker=False,
    ).to(device)

    if device == "cpu":
        pipe.enable_attention_slicing()

    _pipeline = pipe
    logger.info("Stable Diffusion loaded on %s", device)
    return _pipeline


def _stable_diffusion_image(prompt: str, output_dir: str, seed: int | None = None) -> str:
    import torch

    pipe = _load_stable_diffusion_pipeline()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    generator = torch.Generator(device=device).manual_seed(seed) if seed is not None else None

    full_prompt = f"academic illustration, {prompt}"
    full_prompt = " ".join(full_prompt.split()[:70])
    logger.info("Generating Stable Diffusion image for prompt: %s", full_prompt[:80])

    result = pipe(
        full_prompt,
        negative_prompt="blurry, low quality, distorted, watermark, signature",
        num_inference_steps=int(os.getenv("SD_STEPS", "12")),
        guidance_scale=6.0,
        generator=generator,
        height=384,
        width=384,
    )

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    filepath = os.path.join(output_dir, f"{uuid.uuid4().hex}.png")
    result.images[0].save(filepath)
    logger.info("Stable Diffusion image saved to %s", filepath)
    return filepath


def generate_image(prompt: str, output_dir: str, seed: int | None = None) -> str:
    """
    Generate an image from a prompt and save it to output_dir.
    Returns the path to the saved PNG file.
    """
    backend = os.getenv("IMAGE_BACKEND", "local").lower().strip()
    if backend == "stable_diffusion":
        return _stable_diffusion_image(prompt, output_dir, seed)
    return _local_concept_image(prompt, output_dir, seed)
