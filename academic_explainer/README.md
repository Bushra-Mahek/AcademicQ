# AcademiQ — Multi-Modal Academic Explainer

> Converts any complex academic paragraph into a **3-bullet summary**, a **concept illustration**, and a **voice narration** — all in one click.

---

## Architecture

```
academic_explainer/
├── backend/
│   ├── main.py                  # FastAPI entrypoint
│   ├── api/
│   │   └── routes.py            # POST /generate, GET /file/*
│   ├── services/
│   │   ├── llm_service.py       # LangChain + GPT-4o
│   │   ├── image_service.py     # Stable Diffusion via diffusers
│   │   └── audio_service.py     # OpenAI TTS / ElevenLabs
│   └── utils/
│       └── cache.py             # Disk-based result cache
├── frontend/
│   └── app.py                   # Streamlit UI
├── outputs/
│   ├── images/                  # Generated PNGs
│   └── audio/                   # Generated MP3s
├── .env.example
├── requirements.txt
└── run.sh
```

---

## Quick Start

### 1. Clone / navigate

```bash
cd academic_explainer
```

### 2. Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

> **GPU note**: If you have a CUDA-capable GPU, install the matching `torch` wheel first:
> ```bash
> pip install torch --index-url https://download.pytorch.org/whl/cu121
> ```
> The pipeline auto-detects GPU/CPU.

### 4. Configure API keys

```bash
cp .env.example .env
# Edit .env and set OPENAI_API_KEY
```

| Variable | Required | Description |
|---|---|---|
| `OPENAI_API_KEY` | ✅ Yes | Used for GPT-4o (LLM) and OpenAI TTS |
| `ELEVENLABS_API_KEY` | Optional | If set, ElevenLabs TTS is used instead of OpenAI |
| `SD_MODEL_ID` | Optional | HuggingFace model ID (default: `runwayml/stable-diffusion-v1-5`) |
| `IMAGE_SEED` | Optional | Integer seed for reproducible images (default: random) |

### 5. Run

**Option A — single command (recommended)**
```bash
./run.sh
```

**Option B — manual**
```bash
# Terminal 1
python -m backend.main

# Terminal 2
streamlit run frontend/app.py
```

Then open: **http://localhost:8501**

---

## API Reference

### `POST /api/v1/generate`

```json
// Request
{
  "text": "The hippocampus plays a central role...",
  "seed": 42
}

// Response
{
  "summary": ["bullet 1", "bullet 2", "bullet 3"],
  "image_path": "outputs/images/abc123.png",
  "audio_path": "outputs/audio/def456.mp3",
  "cached": false
}
```

### `GET /api/v1/file/image/{filename}`
### `GET /api/v1/file/audio/{filename}`

Serve generated files directly.

Interactive docs: **http://localhost:8000/docs**

---

## Notes

- **First run** downloads the Stable Diffusion model (~4 GB). Subsequent runs use the cached model.
- **CPU-only machines**: Image generation takes 2–5 minutes per image. Use a smaller model like `hf-internal-testing/tiny-stable-diffusion-pipe` for testing.
- **Caching**: Results are cached for 7 days in `.cache/`. Delete this folder to force regeneration.
