"""FastAPI server for Bead Pattern Generator."""
from __future__ import annotations

import json
import logging
import os
import time
import uuid
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

from config import Config, CropMode
from image_loader import load_with_alpha
from main import build_pattern
from palette_loader import list_presets, load_preset_palette
from renderer_png import render_png
from statistics import compute_statistics

OUTPUTS_DIR = Path(__file__).parent / "outputs"
STATIC_DIR = Path(__file__).parent / "static"
OUTPUTS_DIR.mkdir(exist_ok=True)
_AVAILABLE_PRESETS = {p["id"] for p in list_presets()}

# ---- Usage logging (business-level, daily-rotated) ----
LOGS_DIR = Path(__file__).parent / "logs"
LOGS_DIR.mkdir(exist_ok=True)
usage_logger = logging.getLogger("pindou.usage")
usage_logger.setLevel(logging.INFO)
usage_logger.propagate = False
_usage_handler = TimedRotatingFileHandler(
    LOGS_DIR / "usage.log", when="midnight", backupCount=30, encoding="utf-8"
)
_usage_handler.suffix = "%Y-%m-%d"
_usage_handler.setFormatter(logging.Formatter("%(asctime)s\t%(message)s"))
usage_logger.addHandler(_usage_handler)

# ---- Rate limiting ----
RATE_LIMIT = 10       # max requests
RATE_WINDOW = 60      # per N seconds
_rate_buckets: dict[str, list[float]] = {}

# ---- File retention ----
MAX_FILE_AGE = 600  # 10 minutes in seconds

# ---- Upload size ----
MAX_UPLOAD_BYTES = 30 * 1024 * 1024  # 30 MB


def _cleanup_old_files():
    """Remove uploaded & generated files older than MAX_FILE_AGE seconds."""
    now = time.time()
    for p in OUTPUTS_DIR.iterdir():
        if p.is_file():
            age = now - p.stat().st_mtime
            if age > MAX_FILE_AGE:
                try:
                    p.unlink()
                except OSError:
                    pass


def _check_rate_limit(ip: str):
    now = time.time()
    bucket = _rate_buckets.get(ip)
    if bucket is None:
        _rate_buckets[ip] = [now]
        return
    # prune expired entries
    bucket[:] = [t for t in bucket if now - t < RATE_WINDOW]
    bucket.append(now)
    if len(bucket) > RATE_LIMIT:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded. Max {RATE_LIMIT} requests per {RATE_WINDOW}s.",
        )


def _real_ip(request: Request) -> str:
    """Client IP, trusting the X-Real-IP header set by the nginx reverse proxy."""
    xri = request.headers.get("x-real-ip")
    if xri:
        return xri.strip()
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


app = FastAPI(title="Bead Pattern Generator")
app.mount("/outputs", StaticFiles(directory=str(OUTPUTS_DIR)), name="outputs")


@app.get("/")
async def index() -> HTMLResponse:
    return HTMLResponse((STATIC_DIR / "index.html").read_text())


@app.get("/api/presets")
async def presets() -> JSONResponse:
    """Return the available color presets for the frontend dropdown."""
    return JSONResponse(list_presets())


@app.post("/api/generate")
async def generate(
    request: Request,
    image: UploadFile = File(...),
    width: int = Form(64),
    height: int = Form(64),
    preset: str = Form("48"),
    dither: bool = Form(True),
    crop_mode: str = Form("contain"),
    auto_trim: bool = Form(True),
    trim_margin: int = Form(2),
    export_pdf: bool = Form(False),
    export_excel: bool = Form(False),
):
    ip = _real_ip(request)
    ua = request.headers.get("user-agent", "")
    t0 = time.time()

    if preset not in _AVAILABLE_PRESETS:
        raise HTTPException(status_code=400, detail=f"Unknown preset: {preset}")

    def _log(status: str, **extra):
        rec = {
            "ip": ip, "ua": ua, "filename": image.filename or "",
            "width": width, "height": height, "preset": preset,
            "dither": dither, "crop_mode": crop_mode, "auto_trim": auto_trim,
            "export_pdf": export_pdf, "export_excel": export_excel,
            "status": status, "ms": int((time.time() - t0) * 1000),
        }
        rec.update(extra)
        usage_logger.info(json.dumps(rec, ensure_ascii=False))

    try:
        _check_rate_limit(ip)
    except HTTPException:
        _log("rate_limited")
        raise

    _cleanup_old_files()

    # Validate file size (max 10 MB)
    content = await image.read()
    if len(content) > MAX_UPLOAD_BYTES:
        _log("too_large", size=len(content))
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Max {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
        )

    ext = os.path.splitext(image.filename or "image.png")[1] or ".png"
    input_path = OUTPUTS_DIR / f"input_{uuid.uuid4().hex}{ext}"
    input_path.write_bytes(content)

    cfg = Config(
        width=width,
        height=height,
        preset=preset,
        dither=dither,
        crop_mode=CropMode(crop_mode),
        auto_trim=auto_trim,
        trim_margin=trim_margin,
        seed=42,
    )

    try:
        palette = load_preset_palette(preset)
        rgb, empty_mask = load_with_alpha(str(input_path))
        pattern = build_pattern(rgb, empty_mask, cfg, palette)
        stats = compute_statistics(pattern)

        token = uuid.uuid4().hex[:12]
        png_path = OUTPUTS_DIR / f"pattern_{token}.png"
        render_png(pattern, stats, cfg, str(png_path))

        result = {
            "png": f"/outputs/{png_path.name}",
            "stats": {
                "width": pattern.width,
                "height": pattern.height,
                "colors": stats.total_colors,
                "beads": stats.total_beads,
            },
        }

        if export_pdf:
            from renderer_pdf import render_pdf
            pdf_path = OUTPUTS_DIR / f"pattern_{token}.pdf"
            render_pdf(pattern, stats, cfg, str(pdf_path))
            result["pdf"] = f"/outputs/{pdf_path.name}"

        if export_excel:
            from renderer_excel import render_excel
            xlsx_path = OUTPUTS_DIR / f"pattern_{token}.xlsx"
            render_excel(pattern, stats, cfg, str(xlsx_path))
            result["xlsx"] = f"/outputs/{xlsx_path.name}"

        _log("ok", size=len(content), colors=stats.total_colors,
             beads=stats.total_beads, token=token)
        return result
    except HTTPException:
        raise
    except Exception as e:
        _log("server_error", size=len(content), error=str(e))
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        input_path.unlink(missing_ok=True)


if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
