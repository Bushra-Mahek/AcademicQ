"""Streamlit frontend for the Multi-Modal Academic Explainer."""

import os
import time
from pathlib import Path

import httpx
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AcademiQ · Study Card Generator",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&family=DM+Sans:wght@300;400;500;600&family=JetBrains+Mono:wght@400;500&display=swap');

/* ── Global reset ── */
html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }

.stApp {
    background: #0D0F14;
    color: #E8E4DC;
}

/* ── Header ── */
.app-header {
    text-align: center;
    padding: 3rem 0 1.5rem;
    border-bottom: 1px solid #1E2230;
    margin-bottom: 2.5rem;
}
.app-header h1 {
    font-family: 'DM Serif Display', serif;
    font-size: 3.2rem;
    letter-spacing: -0.02em;
    color: #E8E4DC;
    margin: 0;
    line-height: 1.1;
}
.app-header h1 span { color: #C8A96E; font-style: italic; }
.app-header p {
    font-size: 1rem;
    color: #6B7280;
    margin-top: 0.5rem;
    font-weight: 300;
    letter-spacing: 0.05em;
    text-transform: uppercase;
}

/* ── Input panel ── */
.input-label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem;
    letter-spacing: 0.15em;
    text-transform: uppercase;
    color: #C8A96E;
    margin-bottom: 0.4rem;
}

/* ── Streamlit textarea override ── */
textarea {
    background: #131620 !important;
    border: 1px solid #2A2F3E !important;
    border-radius: 6px !important;
    color: #E8E4DC !important;
    font-family: 'DM Sans', sans-serif !important;
    font-size: 0.95rem !important;
    line-height: 1.7 !important;
    resize: vertical !important;
}
textarea:focus { border-color: #C8A96E !important; }

/* ── Button ── */
.stButton > button {
    width: 100%;
    background: #C8A96E;
    color: #0D0F14;
    font-family: 'DM Sans', sans-serif;
    font-weight: 600;
    font-size: 0.95rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    border: none;
    border-radius: 4px;
    padding: 0.85rem 1.5rem;
    cursor: pointer;
    transition: all 0.2s ease;
}
.stButton > button:hover {
    background: #E0C285;
    transform: translateY(-1px);
}
.stButton > button:active { transform: translateY(0); }

/* ── Study card output ── */
.study-card {
    background: #131620;
    border: 1px solid #1E2230;
    border-radius: 8px;
    overflow: hidden;
}
.card-header {
    background: #1A1E2C;
    padding: 1rem 1.5rem;
    border-bottom: 1px solid #1E2230;
    display: flex;
    align-items: center;
    gap: 0.6rem;
}
.card-header-text {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem;
    letter-spacing: 0.15em;
    text-transform: uppercase;
    color: #6B7280;
}
.card-body { padding: 1.5rem; }

/* ── Bullet summary ── */
.bullet-item {
    display: flex;
    align-items: flex-start;
    gap: 0.75rem;
    padding: 0.85rem 0;
    border-bottom: 1px solid #1A1E2C;
}
.bullet-item:last-child { border-bottom: none; }
.bullet-num {
    font-family: 'DM Serif Display', serif;
    font-style: italic;
    font-size: 1.4rem;
    color: #C8A96E;
    line-height: 1;
    min-width: 1.5rem;
    margin-top: 0.1rem;
}
.bullet-text {
    font-size: 0.95rem;
    color: #C8C4BC;
    line-height: 1.65;
    font-weight: 300;
}

/* ── Status badges ── */
.badge-cached {
    display: inline-block;
    background: #1A2E1A;
    color: #4ADE80;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.65rem;
    padding: 0.2rem 0.5rem;
    border-radius: 3px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    margin-left: 0.5rem;
}
.badge-new {
    display: inline-block;
    background: #1A1E2E;
    color: #818CF8;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.65rem;
    padding: 0.2rem 0.5rem;
    border-radius: 3px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    margin-left: 0.5rem;
}

/* ── Divider ── */
hr { border-color: #1E2230 !important; }

/* ── Spinner text ── */
.stSpinner > div { color: #C8A96E !important; }

/* ── Hide Streamlit chrome ── */
#MainMenu, footer, header { visibility: hidden; }
.block-container { padding-top: 1rem; max-width: 1200px; }

/* ── Audio player ── */
audio {
    width: 100%;
    border-radius: 4px;
    filter: invert(1) hue-rotate(180deg);
}
</style>
""",
    unsafe_allow_html=True,
)

# ── Header ───────────────────────────────────────────────────────────────────
st.markdown(
    """
<div class="app-header">
  <h1>Academi<span>Q</span></h1>
  <p>Multi-modal academic study card generator</p>
</div>
""",
    unsafe_allow_html=True,
)

# ── Layout ───────────────────────────────────────────────────────────────────
left_col, spacer, right_col = st.columns([5, 1, 6])

# ── Left Panel: Input ─────────────────────────────────────────────────────────
with left_col:
    st.markdown('<div class="input-label">📄 Academic Paragraph</div>', unsafe_allow_html=True)

    paragraph = st.text_area(
        label="",
        placeholder=(
            "Paste a complex academic paragraph here…\n\n"
            "e.g. 'The hippocampus plays a central role in the consolidation of "
            "information from short-term memory to long-term memory…'"
        ),
        height=280,
        key="paragraph_input",
        label_visibility="collapsed",
    )

    with st.expander("⚙️  Advanced Options", expanded=False):
        seed_input = st.number_input(
            "Image seed (0 = random)",
            min_value=0,
            max_value=2**31 - 1,
            value=42,
            step=1,
        )
        use_seed = st.checkbox("Use fixed seed for reproducibility", value=True)

    st.markdown("<br>", unsafe_allow_html=True)
    generate_btn = st.button("✦  Generate Study Card", use_container_width=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        """
<div style="color:#3A3F50;font-size:0.78rem;line-height:1.6;">
  <strong style="color:#4A5068;">How it works</strong><br>
  1. Gemini distills 3 key insights<br>
  2. A generated concept visual is created<br>
  3. Local speech narrates the summary
</div>
""",
        unsafe_allow_html=True,
    )

# ── Right Panel: Output ───────────────────────────────────────────────────────
with right_col:
    result_placeholder = st.empty()

    if generate_btn:
        if not paragraph or len(paragraph.strip()) < 50:
            result_placeholder.warning(
                "Please enter a paragraph of at least 50 characters."
            )
        else:
            seed = seed_input if use_seed else 0

            with st.spinner("Thinking, visualising, narrating…"):
                try:
                    start = time.time()
                    payload = {"text": paragraph.strip()}
                    if use_seed and seed_input > 0:
                        payload["seed"] = seed_input

                    response = httpx.post(
                        f"{API_BASE}/generate",
                        json=payload,
                        timeout=300,
                    )
                    response.raise_for_status()
                    data = response.json()
                    elapsed = time.time() - start

                except httpx.HTTPStatusError as e:
                    st.error(f"API error {e.response.status_code}: {e.response.text}")
                    st.stop()
                except httpx.RequestError as e:
                    st.error(
                        f"Could not reach the backend at `{API_BASE}`. "
                        "Is it running? (`python -m backend.main`)"
                    )
                    st.stop()

            summary = data["summary"]
            image_path = data["image_path"]
            audio_path = data["audio_path"]
            cached = data.get("cached", False)

            badge = (
                '<span class="badge-cached">⚡ cached</span>'
                if cached
                else f'<span class="badge-new">✦ generated in {elapsed:.1f}s</span>'
            )

            # ── Summary card ──
            bullets_html = "".join(
                f"""
            <div class="bullet-item">
              <div class="bullet-num">{i + 1}</div>
              <div class="bullet-text">{point}</div>
            </div>"""
                for i, point in enumerate(summary)
            )

            st.markdown(
                f"""
<div class="study-card">
  <div class="card-header">
    <div class="card-header-text">Summary {badge}</div>
  </div>
  <div class="card-body">
    {bullets_html}
  </div>
</div>
""",
                unsafe_allow_html=True,
            )

            st.markdown("<br>", unsafe_allow_html=True)

            # ── Image + Audio side by side ──
            img_col, aud_col = st.columns([1, 1])

            with img_col:
                st.markdown(
                    '<div class="input-label">🖼 Concept Illustration</div>',
                    unsafe_allow_html=True,
                )
                if Path(image_path).exists():
                    st.image(image_path, use_container_width=True)
                else:
                    # Fetch via API
                    filename = Path(image_path).name
                    img_url = f"{API_BASE}/file/image/{filename}"
                    st.image(img_url, use_container_width=True)

            with aud_col:
                st.markdown(
                    '<div class="input-label">🔊 Voice Narration</div>',
                    unsafe_allow_html=True,
                )
                if Path(audio_path).exists():
                    with open(audio_path, "rb") as af:
                        audio_bytes = af.read()
                    audio_format = (
                        "audio/wav"
                        if Path(audio_path).suffix.lower() == ".wav"
                        else "audio/mp3"
                    )
                    st.audio(audio_bytes, format=audio_format)
                else:
                    filename = Path(audio_path).name
                    audio_url = f"{API_BASE}/file/audio/{filename}"
                    st.markdown(
                        f'<audio controls src="{audio_url}"></audio>',
                        unsafe_allow_html=True,
                    )

    else:
        # Placeholder state
        st.markdown(
            """
<div style="
  border: 1px dashed #1E2230;
  border-radius: 8px;
  padding: 3rem 2rem;
  text-align: center;
  color: #3A3F50;
">
  <div style="font-size:2.5rem;margin-bottom:1rem;">📖</div>
  <div style="font-family:'DM Serif Display',serif;font-size:1.2rem;color:#4A5068;margin-bottom:0.5rem;">
    Your study card will appear here
  </div>
  <div style="font-size:0.85rem;font-weight:300;">
    Enter a paragraph on the left and click <em>Generate Study Card</em>
  </div>
</div>
""",
            unsafe_allow_html=True,
        )
