"""Photo selection, webcam capture, and privacy cleanup utilities."""

import os
from pathlib import Path
from typing import Optional

from PIL import Image

from settings import CHARACTERS_DIR


SUPPORTED_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp", ".webp")


def open_image_file_dialog() -> Optional[Path]:
    """Open a native file picker for selecting a player photograph."""
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        file_path = filedialog.askopenfilename(
            title="Select Face Photograph",
            filetypes=[
                ("Image Files", "*.png *.jpg *.jpeg *.bmp *.webp"),
                ("All Files", "*.*"),
            ],
        )
        root.destroy()
        if not file_path:
            return None
        path = Path(file_path)
        if path.exists() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
            return path
        return None
    except Exception:
        return None


def load_image_for_editor(path: Path) -> Optional[Image.Image]:
    """Safely load an image from disk as RGBA for live preview cropping."""
    try:
        if not path.exists():
            return None
        with Image.open(path) as img:
            return img.convert("RGBA")
    except Exception:
        return None


def capture_webcam_temp(temp_name: str = "webcam_temp.png") -> Optional[Path]:
    """Capture a single frame from the default webcam if available."""
    try:
        import cv2

        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            cap.release()
            return None
        ok, frame = False, None
        for _ in range(5):
            ok, frame = cap.read()
        cap.release()
        if not ok or frame is None:
            return None
        CHARACTERS_DIR.mkdir(parents=True, exist_ok=True)
        temp_path = CHARACTERS_DIR / temp_name
        cv2.imwrite(str(temp_path), frame)
        return temp_path
    except Exception:
        return None


def delete_face_file(face_path: Optional[str]) -> bool:
    """Remove a user-uploaded face PNG from disk for privacy (preserving shared default assets)."""
    if not face_path:
        return False
    try:
        p = Path(face_path)
        if p.name in ("porattam_avatar_3d.png", "default_3d_face.png"):
            return False
        if p.exists() and p.is_file():
            os.remove(p)
            return True
    except OSError:
        return False
    return False

