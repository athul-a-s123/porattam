"""OpenCV face detection and Pillow circular-mask avatar cropping."""

import os
from pathlib import Path
from typing import Optional, Tuple

try:
    import cv2  # Optional on Android/APK builds
    import numpy as np
except ImportError:
    cv2 = None  # type: ignore[assignment]
    np = None  # type: ignore[assignment]
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from settings import CHARACTERS_DIR


def detect_face_center(image_path: Path) -> Tuple[float, float, float]:
    """Return normalized (cx, cy, zoom) around the largest detected face, or center fallback."""
    if cv2 is None:
        return (0.5, 0.45, 1.15)
    img = cv2.imread(str(image_path))
    if img is None:
        return (0.5, 0.5, 1.0)

    h, w = img.shape[:2]
    min_dim = max(1, min(w, h))

    # OpenCV 4.x Haar Cascade path when available
    cascade_cls = getattr(cv2, "CascadeClassifier", None)
    if cascade_cls is not None and hasattr(cv2, "data"):
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        cascade_path = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        detector = cascade_cls(cascade_path)
        faces = detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(36, 36))
        if len(faces) > 0:
            fx, fy, fw, fh = max(faces, key=lambda rect: rect[2] * rect[3])
            cx = (fx + fw * 0.5) / w
            cy = (fy + fh * 0.48) / h
            face_ratio = max(fw, fh) / min_dim
            zoom = max(1.0, min(3.2, 0.68 / max(0.15, face_ratio)))
            return (float(cx), float(cy), float(zoom))

    # OpenCV 5.x fallback: YCrCb skin-region contour centroid framing
    ycrcb = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb)
    mask = cv2.inRange(ycrcb, np.array([0, 133, 77], dtype=np.uint8), np.array([255, 173, 127], dtype=np.uint8))
    mask = cv2.GaussianBlur(mask, (5, 5), 0)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    valid = [c for c in contours if cv2.contourArea(c) > (w * h) * 0.015]
    if valid:
        biggest = max(valid, key=cv2.contourArea)
        fx, fy, fw, fh = cv2.boundingRect(biggest)
        # Ignore full-frame uniform backgrounds
        if fw < w * 0.92 or fh < h * 0.92:
            cx = (fx + fw * 0.5) / w
            cy = (fy + min(fh, fw * 1.2) * 0.45) / h
            face_ratio = max(fw, min(fh, fw * 1.2)) / min_dim
            zoom = max(1.0, min(2.8, 0.72 / max(0.2, face_ratio)))
            return (float(cx), float(cy), float(zoom))

    return (0.5, 0.45, 1.15)


def crop_face_to_avatar(
    source_image: Image.Image,
    center_norm: Tuple[float, float] = (0.5, 0.5),
    zoom: float = 1.0,
    output_size: int = 128,
) -> Image.Image:
    """Crop, zoom, and apply a soft circular alpha mask to remove background."""
    img = ImageOps.exif_transpose(source_image).convert("RGBA")
    w, h = img.size
    min_dim = min(w, h)
    zoom = max(1.0, min(4.0, zoom))
    crop_side = max(16.0, min_dim / zoom)

    cx = max(0.0, min(1.0, center_norm[0])) * w
    cy = max(0.0, min(1.0, center_norm[1])) * h

    left = max(0.0, min(w - crop_side, cx - crop_side * 0.5))
    top = max(0.0, min(h - crop_side, cy - crop_side * 0.5))
    right = min(float(w), left + crop_side)
    bottom = min(float(h), top + crop_side)

    cropped = img.crop((int(left), int(top), int(right), int(bottom)))
    resized = cropped.resize((output_size, output_size), Image.Resampling.LANCZOS)

    # Build slightly oval head-shaped alpha mask with subtle edge feathering
    mask = Image.new("L", (output_size, output_size), 0)
    draw = ImageDraw.Draw(mask)
    pad_x = max(2, int(output_size * 0.05))
    pad_y = max(2, int(output_size * 0.03))
    draw.ellipse((pad_x, pad_y, output_size - pad_x, output_size - pad_y), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(radius=1.2))

    # Apply subtle inner border contrast enhancement
    result = Image.new("RGBA", (output_size, output_size), (0, 0, 0, 0))
    result.paste(resized, (0, 0), mask)
    return result


def process_and_save_face(
    source_path: Path,
    dest_name: str,
    center_norm: Optional[Tuple[float, float]] = None,
    zoom: Optional[float] = None,
    output_size: int = 128,
) -> Path:
    """Process a photo into a masked PNG avatar without retaining the raw original photo."""
    CHARACTERS_DIR.mkdir(parents=True, exist_ok=True)
    if center_norm is None or zoom is None:
        dcx, dcy, dzoom = detect_face_center(source_path)
        center_norm = center_norm or (dcx, dcy)
        zoom = zoom if zoom is not None else dzoom

    with Image.open(source_path) as raw_img:
        avatar = crop_face_to_avatar(raw_img, center_norm=center_norm, zoom=zoom, output_size=output_size)

    safe_stem = "".join(c for c in dest_name if c.isalnum() or c in ("_", "-")) or "player"
    out_path = CHARACTERS_DIR / f"{safe_stem}_face.png"
    avatar.save(out_path, format="PNG")
    return out_path


def pil_to_pygame_surface(pil_img: Image.Image):
    """Convert a Pillow RGBA image to a Pygame Surface."""
    import pygame

    rgba = pil_img.convert("RGBA")
    return pygame.image.fromstring(rgba.tobytes(), rgba.size, "RGBA").convert_alpha()


def generate_stylized_face_png(
    dest_name: str,
    skin_rgb: Tuple[int, int, int] = (232, 188, 152),
    hair_rgb: Tuple[int, int, int] = (46, 36, 30),
    visor_rgb: Tuple[int, int, int] = (64, 212, 255),
) -> Path:
    """Create a clean original sample face avatar PNG for quick testing without a photo."""
    CHARACTERS_DIR.mkdir(parents=True, exist_ok=True)
    size = 128
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Head base
    draw.ellipse((8, 6, 120, 122), fill=(*skin_rgb, 255))
    # Hair / cap top
    draw.chord((8, 4, 120, 88), start=180, end=360, fill=(*hair_rgb, 255))
    # Tactical goggles / eyes
    draw.rounded_rectangle((22, 46, 56, 68), radius=8, fill=(24, 30, 40, 255), outline=(*visor_rgb, 255), width=3)
    draw.rounded_rectangle((72, 46, 106, 68), radius=8, fill=(24, 30, 40, 255), outline=(*visor_rgb, 255), width=3)
    draw.rectangle((56, 54, 72, 60), fill=(35, 42, 54, 255))
    # Confident smirk
    draw.arc((44, 76, 86, 102), start=15, end=165, fill=(75, 42, 34, 255), width=4)

    safe_stem = "".join(c for c in dest_name if c.isalnum() or c in ("_", "-")) or "preset"
    out_path = CHARACTERS_DIR / f"{safe_stem}_face.png"
    img.save(out_path, format="PNG")
    return out_path

