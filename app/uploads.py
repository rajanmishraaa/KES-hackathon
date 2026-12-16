import io
import os
import re
import secrets
from pathlib import Path

from fastapi import HTTPException, status
from PIL import Image, ImageOps, UnidentifiedImageError

from app.db import is_vercel

ROOT_DIR = Path(__file__).resolve().parent.parent
MAX_UPLOAD_BYTES = 4 * 1024 * 1024
MAX_IMAGE_DIM = 1200

ALLOWED_FORMATS: dict[str, str] = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp",
}

SAFE_PHOTO_PATH_RE = re.compile(r"^/uploads/[a-f0-9]{32}\.(jpg|png|webp)$")


def get_uploads_dir() -> Path:
    custom = os.environ.get("SECONDSERVE_UPLOADS_DIR", "").strip()
    if custom:
        path = Path(custom)
    elif is_vercel():
        path = Path("/tmp/uploads")
    else:
        path = ROOT_DIR / "uploads"
    path.mkdir(parents=True, exist_ok=True)
    return path


def is_valid_photo_path(photo_path: str | None) -> bool:
    if photo_path is None:
        return True
    return bool(SAFE_PHOTO_PATH_RE.match(photo_path))


def process_and_save_photo(raw: bytes) -> str:
    """Validate an uploaded image (JPG/PNG/WebP <= 4MB), resize <= 1200px, strip metadata, and save randomly."""
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Photo exceeds the 4 MB limit",
        )

    try:
        verifier = Image.open(io.BytesIO(raw))
        fmt = verifier.format
        verifier.verify()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is not a valid image",
        ) from exc

    if fmt not in ALLOWED_FORMATS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JPG, PNG, and WebP images are supported",
        )

    try:
        img = Image.open(io.BytesIO(raw))
        img.load()
        img = ImageOps.exif_transpose(img)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image data is corrupted",
        ) from exc

    img.thumbnail((MAX_IMAGE_DIM, MAX_IMAGE_DIM), Image.Resampling.LANCZOS)

    ext = ALLOWED_FORMATS[fmt]
    if fmt == "JPEG":
        if img.mode in ("RGBA", "LA", "P"):
            rgba = img.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[-1])
            pixel_src = bg
        else:
            pixel_src = img.convert("RGB")
        clean = Image.new("RGB", pixel_src.size)
        clean.paste(pixel_src)
        save_kwargs = {"format": "JPEG", "quality": 85, "optimize": True}
    elif fmt == "PNG":
        target_mode = "RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB"
        pixel_src = img.convert(target_mode)
        clean = Image.new(target_mode, pixel_src.size)
        clean.paste(pixel_src)
        save_kwargs = {"format": "PNG", "optimize": True}
    else:
        target_mode = "RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB"
        pixel_src = img.convert(target_mode)
        clean = Image.new(target_mode, pixel_src.size)
        clean.paste(pixel_src)
        save_kwargs = {"format": "WEBP", "quality": 85}

    uploads_dir = get_uploads_dir()
    filename = f"{secrets.token_hex(16)}{ext}"
    dest = uploads_dir / filename
    clean.save(dest, **save_kwargs)
    return f"/uploads/{filename}"
