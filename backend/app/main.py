"""FastAPI application entrypoint."""

from fastapi import FastAPI

app = FastAPI(title="AI Facial Analysis Platform API")


@app.get("/")
def read_root() -> dict[str, str]:
    return {"status": "ok"}
