
import os
import uuid
import subprocess
from pathlib import Path

import imageio_ffmpeg
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

app = FastAPI(title="CINEAI Video Engine")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

TEMP = Path("/tmp/cineai")
TEMP.mkdir(exist_ok=True)

@app.get("/")
def home():
    return {"message": "CINEAI Video Engine is running"}

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.post("/api/process")
async def process_video(video: UploadFile = File(...)):
    allowed = {".mp4", ".mov", ".mkv", ".webm", ".avi"}
    ext = Path(video.filename or "").suffix.lower()

    if ext not in allowed:
        raise HTTPException(400, "Unsupported video format")

    job = uuid.uuid4().hex
    source = TEMP / f"{job}{ext}"
    output = TEMP / f"{job}_enhanced.mp4"

    try:
        with source.open("wb") as f:
            while chunk := await video.read(1024 * 1024):
                f.write(chunk)

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

        command = [
            ffmpeg, "-y", "-i", str(source),
            "-vf",
            "eq=contrast=1.12:saturation=1.18:brightness=0.01,"
            "unsharp=5:5:0.6:3:3:0.0",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "23",
            "-c:a", "aac",
            "-b:a", "128k",
            "-movflags", "+faststart",
            str(output)
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=1800
        )

        if result.returncode != 0 or not output.exists():
            raise RuntimeError("Video processing failed")

        return {
            "message": "Cinematic enhancement complete!",
            "download_url": f"/download/{output.name}"
        }

    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Processing timed out")
    except Exception as e:
        raise HTTPException(500, str(e))
    finally:
        await video.close()
        if source.exists():
            source.unlink()

@app.get("/download/{filename}")
def download_video(filename: str):
    if Path(filename).name != filename or not filename.endswith("_enhanced.mp4"):
        raise HTTPException(400, "Invalid filename")

    path = TEMP / filename

    if not path.exists():
        raise HTTPException(404, "Video not found")

    return FileResponse(
        path,
        media_type="video/mp4",
        filename="CINEAI_Enhanced.mp4"
              )
  
