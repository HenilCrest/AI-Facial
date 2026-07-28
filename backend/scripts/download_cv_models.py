"""Fetches the MediaPipe FaceLandmarker model asset (TASK-8.2).

The CV stage needs this ~3.6MB model bundle to run at all; it's a binary
model asset, not source code, so it's fetched here rather than committed
(`.gitignore`) — mirroring how e.g. `spacy download` or a Hugging Face model
cache work. Downloaded once per environment (local dev, CI, Replit deploy),
not per request — `mediapipe_service.py` fails fast with a clear setup
error if this hasn't been run yet.

Source: Google's official MediaPipe model asset host (the same host the
`mediapipe` library's own documentation links to for this task) — not a
third-party or untrusted mirror.

Usage:
    python -m scripts.download_cv_models
"""

import urllib.request
from pathlib import Path

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/latest/face_landmarker.task"
)

MODEL_DIR = Path(__file__).resolve().parent.parent / "app/modules/analysis/cv/models"
MODEL_PATH = MODEL_DIR / "face_landmarker.task"


def download() -> None:
    if MODEL_PATH.exists():
        print(f"Model already present at {MODEL_PATH}; nothing to do.")
        return

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {MODEL_URL} -> {MODEL_PATH} ...")
    urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
    print(f"Done ({MODEL_PATH.stat().st_size} bytes).")


if __name__ == "__main__":
    download()
