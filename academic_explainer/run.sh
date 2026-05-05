#!/usr/bin/env bash
# Launch backend + frontend in parallel
set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if [ ! -f .env ]; then
  echo "⚠  No .env found — copying .env.example → .env"
  cp .env.example .env
  echo "   Edit .env and add your OPENAI_API_KEY before continuing."
  exit 1
fi

echo "▶  Starting FastAPI backend on :8000 …"
python -m backend.main &
BACKEND_PID=$!

sleep 2

echo "▶  Starting Streamlit frontend on :8501 …"
streamlit run frontend/app.py \
  --server.port 8501 \
  --server.headless true \
  --browser.gatherUsageStats false &
FRONTEND_PID=$!

echo ""
echo "  Backend  → http://localhost:8000/docs"
echo "  Frontend → http://localhost:8501"
echo ""
echo "  Press Ctrl+C to stop both servers."

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null" EXIT INT TERM
wait
