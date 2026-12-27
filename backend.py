"""Local HTTP backend for receiving and managing microphone recordings.

Run with ``uvicorn backend:app --reload``. Clients send the audio bytes as the
request body to ``POST /recordings`` and may pass a filename query parameter.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse


DATA_DIR = Path(os.getenv("MIC_RECORDINGS_DIR", "recordings")).expanduser()
MAX_UPLOAD_BYTES = int(os.getenv("MIC_MAX_UPLOAD_BYTES", str(100 * 1024 * 1024)))
ALLOWED_EXTENSIONS = {".aac", ".flac", ".m4a", ".mp3", ".ogg", ".wav", ".webm"}
SAFE_FILENAME = re.compile(r"[^A-Za-z0-9._-]+")

app = FastAPI(title="Microphone Backend", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv("MIC_CORS_ORIGINS", "*").split(",")],
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)


def _audio_path(recording_id: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}", recording_id):
        raise HTTPException(status_code=404, detail="Recording not found")
    for extension in ALLOWED_EXTENSIONS:
        path = DATA_DIR / f"{recording_id}{extension}"
        if path.is_file():
            return path
    raise HTTPException(status_code=404, detail="Recording not found")


def _metadata_path(recording_id: str) -> Path:
    return DATA_DIR / f"{recording_id}.json"


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/recordings", status_code=201)
async def create_recording(request: Request, filename: str = "recording.webm") -> dict[str, Any]:
    """Save raw audio bytes from a microphone client.

    Example: ``curl -X POST --data-binary @clip.webm \
      'http://localhost:8000/recordings?filename=clip.webm'``
    """
    original_name = Path(filename).name
    extension = Path(original_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Unsupported audio type")

    announced_size = request.headers.get("content-length")
    if announced_size and int(announced_size) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Recording is too large")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    recording_id = uuid4().hex
    final_path = DATA_DIR / f"{recording_id}{extension}"
    bytes_written = 0
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(dir=DATA_DIR, prefix=".upload-", delete=False) as output:
            temp_path = Path(output.name)
            async for chunk in request.stream():
                bytes_written += len(chunk)
                if bytes_written > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="Recording is too large")
                output.write(chunk)
        if bytes_written == 0:
            raise HTTPException(status_code=400, detail="Audio body is empty")
        os.replace(temp_path, final_path)
        metadata = {
            "id": recording_id,
            "filename": SAFE_FILENAME.sub("_", original_name) or f"recording{extension}",
            "content_type": request.headers.get("content-type", "application/octet-stream"),
            "size_bytes": bytes_written,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        _metadata_path(recording_id).write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return metadata
    except Exception:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        final_path.unlink(missing_ok=True)
        raise


@app.get("/recordings")
async def list_recordings() -> list[dict[str, Any]]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    recordings: list[dict[str, Any]] = []
    for metadata_file in DATA_DIR.glob("*.json"):
        try:
            recordings.append(json.loads(metadata_file.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return sorted(recordings, key=lambda item: item.get("created_at", ""), reverse=True)


@app.get("/recordings/{recording_id}")
async def get_recording(recording_id: str) -> FileResponse:
    path = _audio_path(recording_id)
    return FileResponse(path, media_type="application/octet-stream", filename=path.name)


@app.delete("/recordings/{recording_id}", status_code=204)
async def delete_recording(recording_id: str) -> Response:
    path = _audio_path(recording_id)
    path.unlink()
    _metadata_path(recording_id).unlink(missing_ok=True)
    return Response(status_code=204)
