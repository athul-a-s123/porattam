"""High-resolution anti-aliased combat emblem logo generator for Poorattam."""

import math
from pathlib import Path
from typing import Optional

import pygame
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from settings import IMAGES_DIR


def _find_bold_font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        pygame.font.match_font("impact"),
        pygame.font.match_font("arialblack"),
        pygame.font.match_font("bahnschrift"),
        pygame.font.match_font("segoeui", bold=True),
        pygame.font.match_font("arial", bold=True),
    ]
    for path in candidates:
        if path and Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _find_clean_font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        pygame.font.match_font("segoeui", bold=True),
        pygame.font.match_font("bahnschrift"),
        pygame.font.match_font("arial", bold=True),
    ]
    for path in candidates:
        if path and Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def generate_poorattam_logo_png(output_path: Optional[Path] = None) -> Path:
    """Render a 2x supersampled Mini-Militia-inspired combat crest logo for Poorattam."""
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    out = output_path or (IMAGES_DIR / "poorattam_logo.png")

    # Draw at 2x resolution (1200x380) and downsample to 600x190 for crisp anti-aliasing
    W, H = 1200, 380
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    cx, cy = W // 2, 162

    # 1. Subtle tactical starburst / blast aura behind crest
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse((cx - 290, cy - 135, cx + 290, cy + 135), fill=(255, 110, 28, 70))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=32))
    img = Image.alpha_composite(img, glow)
    draw = ImageDraw.Draw(img)

    # 2. Crossed combat rifles behind the shield
    def draw_rifle(angle_deg: float) -> None:
        rifle = Image.new("RGBA", (420, 120), (0, 0, 0, 0))
        rdraw = ImageDraw.Draw(rifle)
        # Stock
        rdraw.polygon([(20, 56), (95, 48), (95, 76), (24, 88)], fill=(54, 64, 82, 255), outline=(18, 22, 30, 255))
        # Receiver
        rdraw.rounded_rectangle((90, 44, 245, 74), radius=6, fill=(76, 90, 112, 255), outline=(22, 26, 36, 255), width=3)
        # Magazine
        rdraw.polygon([(165, 72), (190, 72), (206, 112), (178, 114)], fill=(44, 52, 68, 255))
        # Barrel & muzzle brake
        rdraw.rectangle((245, 50, 382, 62), fill=(116, 134, 160, 255))
        rdraw.rectangle((378, 46, 404, 66), fill=(255, 128, 36, 255))
        # Scope
        rdraw.rounded_rectangle((132, 26, 212, 42), radius=5, fill=(40, 48, 62, 255), outline=(48, 212, 255, 255), width=2)

        rotated = rifle.rotate(angle_deg, resample=Image.Resampling.BICUBIC, expand=True)
        rx = cx - rotated.width // 2
        ry = cy - rotated.height // 2 - 22
        img.alpha_composite(rotated, (rx, ry))

    draw_rifle(24)
    draw_rifle(-24)
    draw = ImageDraw.Draw(img)

    # 3. Central Armored Shield Emblem + Mini Soldier Helmet Silhouette
    shield_pts = [
        (cx - 106, cy - 116),
        (cx + 106, cy - 116),
        (cx + 96, cy - 20),
        (cx, cy + 44),
        (cx - 96, cy - 20),
    ]
    draw.polygon(shield_pts, fill=(24, 32, 46, 255), outline=(255, 132, 36, 255))
    inner_pts = [
        (cx - 94, cy - 104),
        (cx + 94, cy - 104),
        (cx + 85, cy - 24),
        (cx, cy + 32),
        (cx - 85, cy - 24),
    ]
    draw.polygon(inner_pts, fill=(34, 46, 66, 255), outline=(72, 92, 126, 255))

    # Helmet & tactical visor inside shield
    draw.chord((cx - 48, cy - 96, cx + 48, cy - 12), start=180, end=360, fill=(245, 124, 32, 255))
    draw.ellipse((cx - 42, cy - 74, cx + 42, cy - 10), fill=(42, 54, 74, 255))
    draw.rounded_rectangle((cx - 32, cy - 62, cx - 4, cy - 40), radius=6, fill=(48, 212, 255, 255))
    draw.rounded_rectangle((cx + 4, cy - 62, cx + 32, cy - 40), radius=6, fill=(48, 212, 255, 255))
    # Crosshair ring over shield top
    draw.ellipse((cx - 56, cy - 104, cx + 56, cy + 8), outline=(255, 210, 90, 120), width=3)

    # 4. Main Combat Title: "POORATTAM" with shadow, bevel, and fiery gradient
    title_text = "POORATTAM"
    title_font = _find_bold_font(126)
    tbbox = draw.textbbox((0, 0), title_text, font=title_font)
    tw = tbbox[2] - tbbox[0]
    th = tbbox[3] - tbbox[1]
    tx = cx - tw // 2
    ty = 152

    # Heavy dark 3D drop-shadow / outline
    for ox, oy in [(-5, -5), (5, -5), (-5, 5), (5, 5), (0, 10), (4, 12)]:
        draw.text((tx + ox, ty + oy), title_text, font=title_font, fill=(10, 13, 20, 245))

    # Metallic stroke
    draw.text((tx, ty), title_text, font=title_font, fill=(255, 255, 255, 255), stroke_width=6, stroke_fill=(26, 32, 44, 255))

    # Gradient mask for fiery amber -> crimson lettering
    text_mask = Image.new("L", (W, H), 0)
    mdraw = ImageDraw.Draw(text_mask)
    mdraw.text((tx, ty), title_text, font=title_font, fill=255)

    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(grad)
    for y in range(ty, min(H, ty + th + 28)):
        t = (y - ty) / max(1, th + 16)
        if t < 0.45:
            u = t / 0.45
            r = 255
            g = int(236 - u * 96)
            b = int(130 - u * 95)
        else:
            u = (t - 0.45) / 0.55
            r = int(255 - u * 25)
            g = int(140 - u * 96)
            b = int(35 + u * 28)
        g_draw.line([(tx - 10, y), (tx + tw + 10, y)], fill=(r, g, b, 255))

    img.paste(grad, (0, 0), text_mask)
    draw = ImageDraw.Draw(img)

    # Specular top slash highlight on lettering
    draw.line([(tx + 12, ty + 24), (tx + tw - 12, ty + 24)], fill=(255, 255, 255, 70), width=3)

    # 5. Tactical Ribbon Subtitle
    rib_w, rib_h = 540, 44
    rx1, ry1 = cx - rib_w // 2, 304
    ribbon_pts = [
        (rx1 + 18, ry1),
        (rx1 + rib_w - 18, ry1),
        (rx1 + rib_w, ry1 + rib_h // 2),
        (rx1 + rib_w - 18, ry1 + rib_h),
        (rx1 + 18, ry1 + rib_h),
        (rx1, ry1 + rib_h // 2),
    ]
    draw.polygon(ribbon_pts, fill=(18, 25, 38, 240), outline=(48, 212, 255, 255))
    sub_font = _find_clean_font(24)
    sub_txt = "AIRBORNE COMBAT ARENA"
    sbbox = draw.textbbox((0, 0), sub_txt, font=sub_font)
    sw = sbbox[2] - sbbox[0]
    sh = sbbox[3] - sbbox[1]
    draw.text((cx - sw // 2, ry1 + (rib_h - sh) // 2 - 3), sub_txt, font=sub_font, fill=(235, 244, 255, 255))

    final_img = img.resize((600, 190), Image.Resampling.LANCZOS)
    final_img.save(out, format="PNG")
    return out


def load_poorattam_logo_surface(width: int = 480) -> pygame.Surface:
    """Generate (if needed) and load the Poorattam logo scaled cleanly to target width."""
    path = generate_poorattam_logo_png()
    surf = pygame.image.load(str(path)).convert_alpha()
    aspect = surf.get_height() / max(1, surf.get_width())
    target_h = int(width * aspect)
    return pygame.transform.smoothscale(surf, (width, target_h))
