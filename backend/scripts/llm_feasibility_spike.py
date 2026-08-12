"""Manual feasibility spike for TASK-8.6 CHECKPOINT (Open Item #2).

Not part of any deployment or test path — a one-off script the developer
runs against a real Ollama instance (locally, or on the target Replit
tier) to record the latency/memory numbers this checkpoint's acceptance
criteria calls for, before the LLM stage is trusted in production.

Usage (with Ollama running and the target model pulled):
    ollama pull llama3.2:1b
    python -m scripts.llm_feasibility_spike --url http://localhost:11434 --model llama3.2:1b

Records wall-clock latency for a representative prompt; memory usage
should be read from the runtime's own process (e.g. `ollama ps`, or the
Replit resource monitor) alongside this script's timing, since Python
can't observe another process's RSS portably from here.
"""

import argparse
import time

from app.modules.analysis.ai.llm_client import LLMClient
from app.modules.analysis.ai.prompt_builder import build_prompt
from app.modules.analysis.cv.opencv_service import FacialMeasurements

_SAMPLE_MEASUREMENTS: FacialMeasurements = {
    "face_width_to_height_ratio": 0.85,
    "face_shape": "oval",
    "symmetry_score": 0.92,
    "interocular_distance_ratio": 0.16,
    "eye_width_ratio": 0.12,
    "nose_width_ratio": 0.2,
    "nose_length_ratio": 0.25,
    "mouth_width_ratio": 0.45,
    "lip_fullness_ratio": 0.3,
    "jaw_width_ratio": 0.8,
    "chin_width_ratio": 0.3,
    "brow_to_eye_gap_ratio": 0.05,
    "facial_thirds": {"upper": 0.33, "middle": 0.34, "lower": 0.33},
}
_SAMPLE_RESPONSES = {"q_goal": "General curiosity", "q_skin_type": "Combination"}


def run(runtime_url: str, model: str, timeout_seconds: float) -> None:
    prompt = build_prompt(_SAMPLE_MEASUREMENTS, _SAMPLE_RESPONSES)
    client = LLMClient(runtime_url, model=model, timeout_seconds=timeout_seconds)

    print(f"Runtime: {runtime_url}  Model: {model}")
    print(f"Prompt length: {len(prompt.text)} characters")

    start = time.monotonic()
    response_text = client.generate(prompt.text)
    elapsed = time.monotonic() - start

    print(f"Latency: {elapsed:.2f}s")
    print(f"Response length: {len(response_text)} characters")
    print(
        "Record this latency figure, plus the runtime's memory usage "
        "(`ollama ps` or the hosting platform's resource monitor), in the "
        "TASK-8.6 PR per its acceptance criteria."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:11434")
    parser.add_argument("--model", default="llama3.2:1b")
    parser.add_argument("--timeout", type=float, default=120.0)
    args = parser.parse_args()
    run(args.url, args.model, args.timeout)
