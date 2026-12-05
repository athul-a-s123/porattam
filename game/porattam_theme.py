"""Porattam 3D theme system: 3D character, avatar, 3D logo, backdrops, intro fade, and beveled widgets."""

import math
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore[assignment]

import pygame
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from settings import (
    COLOR_ACCENT,
    COLOR_TEXT,
    IMAGES_DIR,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)


def _pil_to_surface(img: Image.Image) -> pygame.Surface:
    rgba = img.convert("RGBA")
    return pygame.image.fromstring(rgba.tobytes(), rgba.size, "RGBA").convert_alpha()


def _fit_cover(path: Path, size: Tuple[int, int], centering: Tuple[float, float] = (0.5, 0.5)) -> Optional[Image.Image]:
    if not path.exists():
        return None
    with Image.open(path) as raw:
        return ImageOps.fit(raw.convert("RGBA"), size, method=Image.Resampling.LANCZOS, centering=centering)


def _draw_palm_frond(
    draw: ImageDraw.ImageDraw,
    ox: float,
    oy: float,
    angle_deg: float,
    length: float,
    droop: float,
    leaf_count: int,
    leaf_len: float,
    col: Tuple[int, int, int, int],
) -> None:
    """Draw a silhouetted curved tropical palm frond with spiky leaflets."""
    ang = math.radians(angle_deg)
    pts: List[Tuple[float, float]] = []
    for i in range(leaf_count + 1):
        t = i / max(1, leaf_count)
        px = ox + math.cos(ang) * (length * t)
        py = oy + math.sin(ang) * (length * t) + (t * t) * droop
        pts.append((px, py))
    if len(pts) >= 2:
        draw.line(pts, fill=col, width=max(3, int(length * 0.025)))
    for i in range(1, len(pts)):
        t = i / len(pts)
        px, py = pts[i]
        px0, py0 = pts[i - 1]
        seg_a = math.atan2(py - py0, px - px0)
        span = leaf_len * (0.45 + 0.65 * math.sin(t * math.pi))
        for side in (-1.0, 1.0):
            la = seg_a + side * 0.92
            tip_x = px + math.cos(la) * span
            tip_y = py + math.sin(la) * span + span * 0.22
            w_a = seg_a
            bx1 = px + math.cos(w_a) * 5
            by1 = py + math.sin(w_a) * 5
            bx2 = px - math.cos(w_a) * 5
            by2 = py - math.sin(w_a) * 5
            draw.polygon([(bx1, by1), (tip_x, tip_y), (bx2, by2)], fill=col)


def _build_mini_militia_palm_bg_pil(w: int, h: int, brightness: float = 1.0) -> Image.Image:
    """Deep dark indigo Mini Militia sky framed by tropical palm silhouettes."""
    if np is not None:
        y_grad = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
        x_grad = np.abs(np.linspace(-1.0, 1.0, w, dtype=np.float32))[None, :]
        radial = np.clip(1.0 - (x_grad * 0.45 + (y_grad - 0.35) ** 2 * 0.85), 0.0, 1.0)

        r = np.clip((10 + 14 * radial) * brightness, 0, 255).astype(np.uint8)
        g = np.clip((8 + 10 * radial) * brightness, 0, 255).astype(np.uint8)
        b = np.clip((18 + 26 * radial) * brightness, 0, 255).astype(np.uint8)
        rgb = np.stack([r, g, b], axis=2)
        alpha = np.full((h, w, 1), 255, dtype=np.uint8)
        rgba = np.concatenate([rgb, alpha], axis=2)
        base = Image.fromarray(rgba, mode="RGBA")
    else:
        base = Image.new("RGBA", (w, h), (int(10 * brightness), int(8 * brightness), int(18 * brightness), 255))
        gdraw = ImageDraw.Draw(base)
        for step in range(10, 0, -1):
            t = 1.0 - step / 10.0
            rx = int((w * 0.56) * (step / 10.0))
            ry = int((h * 0.48) * (step / 10.0))
            col = (
                max(0, min(255, int((10 + 14 * t) * brightness))),
                max(0, min(255, int((8 + 10 * t) * brightness))),
                max(0, min(255, int((18 + 26 * t) * brightness))),
                255,
            )
            gdraw.ellipse((w // 2 - rx, int(h * 0.35) - ry, w // 2 + rx, int(h * 0.35) + ry), fill=col)

    draw = ImageDraw.Draw(base)
    sil = (4, 4, 8, 255)
    sil_mid = (7, 7, 13, 255)

    # Bottom horizon jungle shrub silhouettes
    for bx in range(-40, w + 80, 62):
        hill_h = 34 + ((bx * 37) % 44)
        draw.polygon(
            [(bx - 48, h), (bx - 12, h - hill_h), (bx + 26, h - hill_h // 2), (bx + 54, h)],
            fill=sil,
        )
    draw.rectangle((0, h - 22, w, h), fill=sil)

    # Left-side giant palm tree trunk & crown
    draw.polygon([(14, h), (52, h), (88, 128), (64, 128)], fill=sil_mid)
    draw.polygon([(110, h), (138, h), (96, 360), (74, 360)], fill=sil)
    for ang, ln, drp in [(-24, 240, 68), (-55, 190, 42), (10, 235, 92), (38, 195, 84), (155, 190, 74), (-145, 175, 48)]:
        _draw_palm_frond(draw, 76, 126, ang, ln, drp, 14, 52, sil)
    for ang, ln, drp in [(-20, 170, 56), (18, 175, 72), (-155, 160, 64), (140, 150, 72)]:
        _draw_palm_frond(draw, 88, 368, ang, ln, drp, 12, 42, sil)

    # Right-side palm trunks & overlapping jungle crowns
    draw.polygon([(w - 46, h), (w - 8, h), (w - 84, 96), (w - 108, 96)], fill=sil_mid)
    draw.polygon([(w - 134, h), (w - 106, h), (w - 72, 410), (w - 94, 410)], fill=sil)
    for ang, ln, drp in [(198, 255, 76), (225, 200, 48), (165, 235, 94), (138, 185, 78), (-18, 185, 58)]:
        _draw_palm_frond(draw, w - 92, 98, ang, ln, drp, 14, 54, sil)
    for ang, ln, drp in [(190, 175, 62), (152, 168, 76), (-14, 150, 56), (28, 140, 62)]:
        _draw_palm_frond(draw, w - 82, 414, ang, ln, drp, 12, 42, sil)

    return base


def _build_porattam_avatar_watermark(w: int, h: int, logo_pil: Optional[Image.Image] = None) -> Image.Image:
    """Subtle dark crossed-rifles + Porattam crest watermark for the Avatar Studio background."""
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cx, cy = w // 2 + 10, h // 2 - 22

    rifle_col = (26, 26, 36, 135)
    for sign in (-1, 1):
        pts = [
            (cx - sign * 240, cy - 170),
            (cx - sign * 224, cy - 186),
            (cx + sign * 215, cy + 160),
            (cx + sign * 195, cy + 178),
        ]
        draw.polygon(pts, fill=rifle_col)
        draw.polygon(
            [
                (cx + sign * 165, cy + 122),
                (cx + sign * 255, cy + 178),
                (cx + sign * 228, cy + 206),
                (cx + sign * 145, cy + 146),
            ],
            fill=rifle_col,
        )

    if logo_pil is not None:
        lw = 460
        lh = int(lw * (logo_pil.height / max(1, logo_pil.width)))
        wm_logo = logo_pil.resize((lw, lh), Image.Resampling.LANCZOS).convert("RGBA")
        alpha_band = wm_logo.getchannel("A").point(lambda a: int(a * 0.22))
        wm_logo.putalpha(alpha_band)
        layer.paste(wm_logo, (cx - lw // 2, cy - lh // 2), wm_logo)

    return layer


def _clean_boot_fringe(hero: Image.Image) -> Image.Image:
    """Trim tiny bright/white fringe pixels around boot soles if present in cutout."""
    if np is not None:
        arr = np.array(hero, dtype=np.uint8)
        h = arr.shape[0]
        bottom_zone = arr[int(h * 0.90) :, :, :]
        near_white = (bottom_zone[:, :, 0] > 215) & (bottom_zone[:, :, 1] > 215) & (bottom_zone[:, :, 2] > 215)
        bottom_zone[near_white, 3] = 0
        return Image.fromarray(arr, mode="RGBA")
    out = hero.copy()
    px = out.load()
    w, h = out.size
    for yy in range(int(h * 0.90), h):
        for xx in range(w):
            r, g, b, a = px[xx, yy]
            if r > 215 and g > 215 and b > 215:
                px[xx, yy] = (r, g, b, 0)
    return out


def _build_porattam_menu_emblem(
    hero_pil: Optional[Image.Image],
    logo_pil: Optional[Image.Image],
) -> pygame.Surface:
    """Compose the user's Porattam 3D commando character and PORATTAM logo for the home screen."""
    W, H = 740, 332
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    # 1. Warm subtle ambient glow behind hero & logo
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse((24, 30, 290, 310), fill=(218, 128, 36, 48))
    gdraw.ellipse((190, 60, 700, 290), fill=(196, 54, 36, 38))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=28))
    img = Image.alpha_composite(img, glow)

    # 2. PORATTAM 3D logo positioned clearly on the center-right
    if logo_pil is not None:
        lw = 490
        lh = int(lw * (logo_pil.height / max(1, logo_pil.width)))
        logo_scaled = logo_pil.resize((lw, lh), Image.Resampling.LANCZOS)
        lx = 224
        ly = max(10, (H - lh) // 2 + 12)
        img.alpha_composite(logo_scaled, (lx, ly))
    else:
        draw = ImageDraw.Draw(img)
        font_big = _load_bold_font(86)
        draw.text((254, 118), "PORATTAM", font=font_big, fill=(244, 246, 250, 255))

    # 3. User's Porattam Commando Character standing boldly alongside the logo
    if hero_pil is not None:
        hh = 304
        hw = int(hh * (hero_pil.width / max(1, hero_pil.height)))
        hero_scaled = _clean_boot_fringe(hero_pil.resize((hw, hh), Image.Resampling.LANCZOS))
        # Ground drop shadow under boots
        sh = Image.new("RGBA", (hw + 24, 28), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse((6, 4, hw + 18, 24), fill=(4, 4, 10, 175))
        sh = sh.filter(ImageFilter.GaussianBlur(radius=5))
        hx = 34
        hy = 12
        img.alpha_composite(sh, (hx - 12, hy + hh - 16))
        img.alpha_composite(hero_scaled, (hx, hy))

    return _pil_to_surface(img)


class PorattamThemeAssets:
    """Caches Mini Militia palm backdrops, emblem logo, avatar watermark, circular avatar, and icons."""

    def __init__(self) -> None:
        from customization.avatar_builder import ensure_default_noobie_assets

        ensure_default_noobie_assets()
        self.hero_pil = self._load_pil(IMAGES_DIR / "porattam_commando_3d.png")
        self.logo_pil = self._load_pil(IMAGES_DIR / "porattam_logo_3d.png")
        self.scenic_pil = self._load_scenic_bg()

        self.tap_to_start = self._build_tap_to_start()
        self.menu_bg = self._build_menu_bg()
        self.screen_bg = self._build_screen_bg()
        self.avatar_bg = self._build_avatar_bg()
        self.menu_emblem = _build_porattam_menu_emblem(self.hero_pil, self.logo_pil)
        self.default_avatar = self._build_default_avatar(64)
        self.logo_menu_surf = self._build_scaled_logo(320)
        self.badge_thumb = self._build_badge_thumb(260)
        self.window_icon = self._build_window_icon()

    def _load_pil(self, path: Path) -> Optional[Image.Image]:
        if not path.exists():
            return None
        with Image.open(path) as raw:
            return raw.convert("RGBA")

    def _load_scenic_bg(self) -> Optional[Image.Image]:
        return _build_mini_militia_palm_bg_pil(SCREEN_WIDTH, SCREEN_HEIGHT, brightness=1.0)

    def _build_tap_to_start(self) -> pygame.Surface:
        return self._build_menu_bg()

    def _build_menu_bg(self) -> pygame.Surface:
        if self.scenic_pil is None:
            surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
            surf.fill((12, 10, 22))
            return surf
        return _pil_to_surface(self.scenic_pil)

    def _build_screen_bg(self) -> pygame.Surface:
        if self.scenic_pil is None:
            surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
            surf.fill((12, 10, 22))
            return surf
        vignette = Image.new("RGBA", (SCREEN_WIDTH, SCREEN_HEIGHT), (8, 7, 16, 85))
        return _pil_to_surface(Image.alpha_composite(self.scenic_pil, vignette))

    def _build_avatar_bg(self) -> pygame.Surface:
        palm = self.scenic_pil.copy() if self.scenic_pil is not None else _build_mini_militia_palm_bg_pil(SCREEN_WIDTH, SCREEN_HEIGHT)
        wm = _build_porattam_avatar_watermark(SCREEN_WIDTH, SCREEN_HEIGHT, self.logo_pil)
        combined = Image.alpha_composite(palm, wm)
        return _pil_to_surface(combined)

    def _build_default_avatar(self, size: int) -> pygame.Surface:
        avatar_path = IMAGES_DIR / "porattam_avatar_3d.png"
        if avatar_path.exists():
            with Image.open(avatar_path) as raw:
                return _pil_to_surface(raw.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS))
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(surf, COLOR_ACCENT, (size // 2, size // 2), size // 2)
        return surf

    def _build_scaled_logo(self, width: int) -> Optional[pygame.Surface]:
        if self.logo_pil is None:
            return None
        lh = int(width * (self.logo_pil.height / max(1, self.logo_pil.width)))
        return _pil_to_surface(self.logo_pil.resize((width, lh), Image.Resampling.LANCZOS))

    def _build_badge_thumb(self, width: int) -> Optional[pygame.Surface]:
        return self._build_scaled_logo(width)

    def _build_window_icon(self) -> Optional[pygame.Surface]:
        avatar_path = IMAGES_DIR / "porattam_avatar_3d.png"
        if avatar_path.exists():
            with Image.open(avatar_path) as raw:
                return _pil_to_surface(raw.convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS))
        return None


_THEME_ASSETS: Optional[PorattamThemeAssets] = None


def get_theme_assets() -> PorattamThemeAssets:
    global _THEME_ASSETS
    if _THEME_ASSETS is None:
        _THEME_ASSETS = PorattamThemeAssets()
    return _THEME_ASSETS


def reset_theme_assets() -> None:
    global _THEME_ASSETS
    _THEME_ASSETS = None


def draw_icon(surface: pygame.Surface, kind: str, center: Tuple[int, int], size: int = 24) -> None:
    """Draw crisp vector icons matching the Porattam menu buttons and side docks."""
    cx, cy = center
    r = size // 2
    if kind == "target":
        pygame.draw.circle(surface, (28, 22, 12), (cx, cy), r, width=3)
        pygame.draw.circle(surface, (214, 34, 34), (cx, cy), max(3, r // 3))
        pygame.draw.line(surface, (28, 22, 12), (cx - r - 4, cy), (cx - 4, cy), 3)
        pygame.draw.line(surface, (28, 22, 12), (cx + 4, cy), (cx + r + 4, cy), 3)
        pygame.draw.line(surface, (28, 22, 12), (cx, cy - r - 4), (cx, cy - 4), 3)
        pygame.draw.line(surface, (28, 22, 12), (cx, cy + 4), (cx, cy + r + 4), 3)
    elif kind == "globe":
        pygame.draw.circle(surface, (112, 214, 255), (cx, cy), r, width=2)
        pygame.draw.ellipse(surface, (112, 214, 255), (cx - r // 2, cy - r, r, r * 2), width=2)
        pygame.draw.line(surface, (112, 214, 255), (cx - r, cy), (cx + r, cy), 2)
        pygame.draw.line(surface, (112, 214, 255), (cx - int(r * 0.8), cy - r // 2), (cx + int(r * 0.8), cy - r // 2), 1)
        pygame.draw.line(surface, (112, 214, 255), (cx - int(r * 0.8), cy + r // 2), (cx + int(r * 0.8), cy + r // 2), 1)
    elif kind == "gamepad":
        pygame.draw.rect(surface, (255, 206, 62), (cx - r, cy - r // 2, r * 2, r + 2), border_radius=7)
        pygame.draw.line(surface, (42, 34, 14), (cx - r // 2 - 3, cy), (cx - r // 2 + 3, cy), 3)
        pygame.draw.line(surface, (42, 34, 14), (cx - r // 2, cy - 3), (cx - r // 2, cy + 3), 3)
        pygame.draw.circle(surface, (224, 52, 48), (cx + r // 2 + 2, cy - 2), 3)
        pygame.draw.circle(surface, (62, 168, 245), (cx + r // 2 - 3, cy + 2), 3)
    elif kind == "trophy":
        pygame.draw.polygon(surface, (255, 204, 54), [(cx - r + 2, cy - r + 2), (cx + r - 2, cy - r + 2), (cx + r // 2, cy + 2), (cx - r // 2, cy + 2)])
        pygame.draw.rect(surface, (226, 158, 32), (cx - 3, cy + 2, 6, 7))
        pygame.draw.rect(surface, (255, 204, 54), (cx - r // 2 - 2, cy + 9, r + 4, 4), border_radius=2)
    elif kind == "quit":
        pygame.draw.rect(surface, (230, 236, 244), (cx - r + 2, cy - r + 2, r + 2, r * 2 - 4), border_radius=2)
        pygame.draw.polygon(surface, (255, 255, 255), [(cx + 2, cy - 5), (cx + r + 2, cy), (cx + 2, cy + 5)])
    elif kind == "gift":
        pygame.draw.rect(surface, (230, 64, 42), (cx - r + 2, cy - r // 2 + 2, r * 2 - 4, r + 4), border_radius=3)
        pygame.draw.rect(surface, (255, 198, 48), (cx - 3, cy - r // 2 + 2, 6, r + 4))
        pygame.draw.rect(surface, (255, 198, 48), (cx - r + 1, cy - r // 2, r * 2 - 2, 6), border_radius=2)
    elif kind == "tasks":
        pygame.draw.rect(surface, (242, 244, 248), (cx - r + 3, cy - r + 4, r * 2 - 6, r * 2 - 6), border_radius=3)
        pygame.draw.rect(surface, (224, 68, 52), (cx - r + 3, cy - r + 4, r * 2 - 6, 6), border_radius=2)
        pygame.draw.line(surface, (52, 184, 88), (cx - 5, cy + 3), (cx - 1, cy + 7), 3)
        pygame.draw.line(surface, (52, 184, 88), (cx - 1, cy + 7), (cx + 6, cy - 1), 3)
    elif kind == "avatar":
        pygame.draw.circle(surface, (238, 242, 248), (cx, cy - 4), r // 2)
        pygame.draw.ellipse(surface, (238, 242, 248), (cx - r + 2, cy + 4, r * 2 - 4, r - 2))
    elif kind == "gear":
        pygame.draw.circle(surface, (226, 234, 244), (cx, cy), r - 2, width=4)
        for a in range(0, 360, 45):
            ang = math.radians(a)
            px = int(cx + math.cos(ang) * (r + 1))
            py = int(cy + math.sin(ang) * (r + 1))
            pygame.draw.circle(surface, (226, 234, 244), (px, py), 3)


class HexCombatButton:
    """Mini Militia angled steel-blue / gold beveled banner matching Doodle Army's exact buttons."""

    def __init__(
        self,
        rect: Tuple[int, int, int, int],
        label: str,
        callback: Optional[Callable[[], None]] = None,
        scheme: str = "blue",
        icon: Optional[str] = None,
        shape: str = "corner",
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.label = label
        self.callback = callback
        self.scheme = scheme
        self.icon = icon
        self.shape = shape
        self.hovered = False

        palettes: Dict[str, Tuple[Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int]]] = {
            "orange": ((246, 130, 28), (194, 82, 12), (255, 194, 114), (255, 255, 255)),
            "gold": ((246, 130, 28), (194, 82, 12), (255, 194, 114), (255, 255, 255)),
            "mm_gold": ((246, 130, 28), (194, 82, 12), (255, 194, 114), (255, 255, 255)),
            "green": ((66, 158, 58), (38, 108, 36), (138, 226, 126), (255, 255, 255)),
            "blue": ((66, 158, 58), (38, 108, 36), (138, 226, 126), (255, 255, 255)),
            "mm_blue": ((66, 158, 58), (38, 108, 36), (138, 226, 126), (255, 255, 255)),
            "purple": ((128, 76, 188), (78, 38, 128), (190, 144, 244), (255, 255, 255)),
            "steel": ((54, 128, 52), (32, 88, 32), (124, 206, 114), (246, 252, 244)),
        }
        self.top_col, self.bot_col, self.rim_col, self.text_col = palettes.get(scheme, palettes["green"])

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                if self.callback:
                    self.callback()
                return True
        return False

    def _build_polygon(self, r: pygame.Rect) -> Tuple[List[Tuple[int, int]], Tuple[int, int], Tuple[int, int]]:
        if self.shape == "top_trap":
            ch = min(42, r.w // 5)
            pts = [
                (r.x + ch, r.y),
                (r.right - ch, r.y),
                (r.right, r.bottom - 2),
                (r.x, r.bottom - 2),
            ]
            return pts, (r.x + ch + 4, r.y + 3), (r.right - ch - 4, r.y + 3)
        if self.shape == "mid_rect":
            ch = 3
            pts = [
                (r.x + ch, r.y),
                (r.right - ch, r.y),
                (r.right, r.y + ch),
                (r.right, r.bottom - ch),
                (r.right - ch, r.bottom),
                (r.x + ch, r.bottom),
                (r.x, r.bottom - ch),
                (r.x, r.y + ch),
            ]
            return pts, (r.x + 6, r.y + 3), (r.right - 6, r.y + 3)
        if self.shape == "bot_trap":
            ch = min(42, r.w // 5)
            pts = [
                (r.x, r.y + 2),
                (r.right, r.y + 2),
                (r.right - ch, r.bottom),
                (r.x + ch, r.bottom),
            ]
            return pts, (r.x + 6, r.y + 4), (r.right - 6, r.y + 4)
        if self.shape in ("corner", "tab_bottom", "bevel"):
            ch = min(28, int(r.h * 0.44))
            pts = [
                (r.x + ch, r.y),
                (r.right, r.y),
                (r.right, r.bottom - ch),
                (r.right - ch, r.bottom),
                (r.x, r.bottom),
                (r.x, r.y + ch),
            ]
            return pts, (r.x + ch + 4, r.y + 3), (r.right - 4, r.y + 3)
        # Fallback hex bevel
        ch = min(22, r.h // 3 + 4)
        pts = [
            (r.x + ch, r.y),
            (r.right - ch, r.y),
            (r.right, r.centery),
            (r.right - ch, r.bottom),
            (r.x + ch, r.bottom),
            (r.x, r.centery),
        ]
        return pts, (r.x + ch + 4, r.y + 3), (r.right - ch - 4, r.y + 3)

    def draw(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        self.hovered = self.rect.collidepoint(pygame.mouse.get_pos())
        r = self.rect.move(0, -1 if self.hovered else 0)
        pts, rim_a, rim_b = self._build_polygon(r)

        shadow_pts = [(px + 2, py + 4) for px, py in pts]
        pygame.draw.polygon(surface, (4, 4, 9), shadow_pts)

        # Render vertical gradient fill clipped to polygon via alpha mask on small local surface
        top_c = tuple(min(255, c + (20 if self.hovered else 0)) for c in self.top_col)
        bot_c = tuple(min(255, c + (20 if self.hovered else 0)) for c in self.bot_col)
        pygame.draw.polygon(surface, top_c, pts)
        # Clip polygon at mid_y for exact lower bevel half without corner bleed
        lower_poly: List[Tuple[float, float]] = []
        mid_y = float(r.centery)
        n = len(pts)
        for i in range(n):
            p1 = pts[i]
            p2 = pts[(i + 1) % n]
            in1 = p1[1] >= mid_y
            in2 = p2[1] >= mid_y
            if in1:
                lower_poly.append(p1)
            if in1 != in2 and abs(p2[1] - p1[1]) > 1e-6:
                t = (mid_y - p1[1]) / (p2[1] - p1[1])
                lower_poly.append((p1[0] + t * (p2[0] - p1[0]), mid_y))
        if len(lower_poly) >= 3:
            pygame.draw.polygon(surface, bot_c, lower_poly)

        # Crisp bevel inner rim & dark outer contour
        pygame.draw.line(surface, self.rim_col, rim_a, rim_b, 2)
        border_col = (255, 224, 152) if self.hovered else (20, 26, 40)
        pygame.draw.polygon(surface, border_col, pts, width=2)

        if self.icon:
            draw_icon(surface, self.icon, (r.x + 28, r.centery), size=22)

        text_cx = r.centerx + (10 if self.icon else 0)
        sh = font.render(self.label, True, (18, 24, 38))
        surface.blit(sh, sh.get_rect(center=(text_cx + 1, r.centery + 2)))
        txt = font.render(self.label, True, self.text_col)
        surface.blit(txt, txt.get_rect(center=(text_cx, r.centery)))


class DockTileButton:
    """Dark beveled steel side-dock tile supporting custom circular avatar surfaces or vector icons."""

    def __init__(
        self,
        rect: Tuple[int, int, int, int],
        label: str,
        icon: str,
        callback: Optional[Callable[[], None]] = None,
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.label = label
        self.icon = icon
        self.callback = callback
        self.hovered = False
        self.custom_surface: Optional[pygame.Surface] = None

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                if self.callback:
                    self.callback()
                return True
        return False

    def draw(self, surface: pygame.Surface, label_font: pygame.font.Font) -> None:
        self.hovered = self.rect.collidepoint(pygame.mouse.get_pos())
        r = self.rect.move(0, -2 if self.hovered else 0)
        pygame.draw.rect(surface, (10, 12, 18), r.move(0, 4), border_radius=12)
        bg = (48, 58, 76) if self.hovered else (32, 39, 52)
        pygame.draw.rect(surface, bg, r, border_radius=12)
        border = COLOR_ACCENT if self.hovered else (92, 108, 134)
        pygame.draw.rect(surface, border, r, width=2, border_radius=12)
        pygame.draw.line(surface, (132, 148, 178), (r.x + 10, r.y + 3), (r.right - 10, r.y + 3), 1)

        if self.custom_surface is not None:
            av = self.custom_surface
            if av.get_size() != (58, 58):
                av = pygame.transform.smoothscale(av, (58, 58))
            cx, cy = r.centerx, r.centery - 12
            surface.blit(av, av.get_rect(center=(cx, cy)))
            pygame.draw.circle(surface, COLOR_ACCENT, (cx, cy), 30, width=2)
            if self.label:
                lbl = label_font.render(self.label, True, COLOR_TEXT)
                surface.blit(lbl, lbl.get_rect(center=(r.centerx, r.bottom - 15)))
        elif self.label:
            draw_icon(surface, self.icon, (r.centerx, r.centery - 11), size=28)
            lbl = label_font.render(self.label, True, COLOR_TEXT)
            surface.blit(lbl, lbl.get_rect(center=(r.centerx, r.bottom - 16)))
        else:
            draw_icon(surface, self.icon, r.center, size=24)


class IntroSplash:
    """Black-screen 'MADE BY NOBODY' left-to-right PUBG-style fade-in and fade-out sequence."""

    def __init__(self, fade_in: float = 1.1, hold: float = 1.0, fade_out: float = 1.1) -> None:
        self.fade_in = fade_in
        self.hold = hold
        self.fade_out = fade_out
        self.elapsed = 0.0
        self.finished = False
        self._cached_font_id: Optional[int] = None
        self._base_surf: Optional[pygame.Surface] = None
        self._orig_alpha: Optional[np.ndarray] = None
        self._work_surf: Optional[pygame.Surface] = None

    def update(self, dt: float) -> None:
        self.elapsed += dt
        if self.elapsed >= (self.fade_in + self.hold + self.fade_out):
            self.finished = True

    def skip(self) -> None:
        self.finished = True

    @property
    def alpha(self) -> int:
        if self.elapsed < self.fade_in:
            t = max(0.0, self.elapsed / max(0.01, self.fade_in))
            return int(255 * (t * t * (3.0 - 2.0 * t)))
        if self.elapsed < self.fade_in + self.hold:
            return 255
        out_t = (self.elapsed - self.fade_in - self.hold) / max(0.01, self.fade_out)
        t = max(0.0, min(1.0, 1.0 - out_t))
        return int(255 * (t * t * (3.0 - 2.0 * t)))

    def _ensure_text_cache(self, title_font: pygame.font.Font) -> None:
        fid = id(title_font)
        if self._base_surf is not None and self._cached_font_id == fid:
            return
        text = "MADE BY NOBODY"
        pil_font: Optional[ImageFont.FreeTypeFont] = None
        for fpath in (
            "C:/Windows/Fonts/bahnschrift.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ):
            if Path(fpath).exists():
                try:
                    pil_font = ImageFont.truetype(fpath, 148)
                    if "bahnschrift" in fpath.lower():
                        try:
                            pil_font.set_variation_by_axes([680, 75])
                        except Exception:
                            pass
                    break
                except OSError:
                    pass

        if pil_font is not None:
            tmp = Image.new("RGBA", (2000, 220), (0, 0, 0, 0))
            tdraw = ImageDraw.Draw(tmp)
            tdraw.text((16, 18), text, font=pil_font, fill=(248, 248, 250, 255))
            bbox = tmp.getbbox()
            if bbox:
                cropped = tmp.crop(bbox)
                cond_w = max(40, int(cropped.width * 0.52))
                cond_h = max(40, int(cropped.height * 1.12))
                condensed = cropped.resize((cond_w, cond_h), Image.Resampling.LANCZOS)
                padded = Image.new("RGBA", (cond_w + 16, cond_h + 16), (0, 0, 0, 0))
                padded.paste(condensed, (8, 8), condensed)
                base = _pil_to_surface(padded)
            else:
                base = title_font.render(text, True, (246, 246, 248))
        else:
            tracking = 4
            glyphs = [title_font.render(ch, True, (246, 246, 248)) for ch in text]
            total_w = sum(g.get_width() for g in glyphs) + tracking * max(0, len(glyphs) - 1)
            max_h = max((g.get_height() for g in glyphs), default=44)
            raw_surf = pygame.Surface((total_w + 8, max_h + 8), pygame.SRCALPHA)
            gx = 4
            for g in glyphs:
                raw_surf.blit(g, (gx, 4 + (max_h - g.get_height()) // 2))
                gx += g.get_width() + tracking
            base = pygame.transform.smoothscale(
                raw_surf,
                (max(40, int(raw_surf.get_width() * 0.56)), int(raw_surf.get_height() * 1.35)),
            )

        self._cached_font_id = fid
        self._base_surf = base
        self._work_surf = base.copy()
        self._orig_alpha = pygame.surfarray.array_alpha(base).astype(np.float32) if np is not None else None

    def draw(
        self,
        surface: pygame.Surface,
        title_font: pygame.font.Font,
        sub_font: Optional[pygame.font.Font] = None,
    ) -> None:
        surface.fill((0, 0, 0))
        if self.finished:
            return
        self._ensure_text_cache(title_font)
        assert self._base_surf is not None and self._work_surf is not None

        w = self._base_surf.get_width()
        h = self._base_surf.get_height()
        soft = 0.28

        if np is not None and self._orig_alpha is not None:
            x = np.linspace(0.0, 1.0, w, dtype=np.float32)
            if self.elapsed < self.fade_in:
                p = max(0.0, min(1.0, self.elapsed / max(0.01, self.fade_in)))
                head = -soft + p * (1.0 + 2.0 * soft)
                mask = np.clip((head - x) / soft, 0.0, 1.0)
                mask = mask * mask * (3.0 - 2.0 * mask)
            elif self.elapsed < self.fade_in + self.hold:
                mask = np.ones_like(x)
            else:
                p = max(0.0, min(1.0, (self.elapsed - self.fade_in - self.hold) / max(0.01, self.fade_out)))
                tail = -soft + p * (1.0 + 2.0 * soft)
                mask = np.clip((x - tail) / soft, 0.0, 1.0)
                mask = mask * mask * (3.0 - 2.0 * mask)

            px_alpha = pygame.surfarray.pixels_alpha(self._work_surf)
            px_alpha[:, :] = np.clip(self._orig_alpha * mask[:, None], 0, 255).astype(np.uint8)
            del px_alpha
            surface.blit(self._work_surf, self._work_surf.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)))
            return

        # Pure SDL2 fallback (zero NumPy required, ideal for Android APK)
        work = self._base_surf.copy()
        mask_surf = pygame.Surface((w, h), pygame.SRCALPHA)
        for col_x in range(0, w, 4):
            xu = col_x / max(1, w - 1)
            if self.elapsed < self.fade_in:
                p = max(0.0, min(1.0, self.elapsed / max(0.01, self.fade_in)))
                head = -soft + p * (1.0 + 2.0 * soft)
                t = max(0.0, min(1.0, (head - xu) / soft))
            elif self.elapsed < self.fade_in + self.hold:
                t = 1.0
            else:
                p = max(0.0, min(1.0, (self.elapsed - self.fade_in - self.hold) / max(0.01, self.fade_out)))
                tail = -soft + p * (1.0 + 2.0 * soft)
                t = max(0.0, min(1.0, (xu - tail) / soft))
            m = t * t * (3.0 - 2.0 * t)
            a = int(255 * m)
            pygame.draw.rect(mask_surf, (255, 255, 255, a), (col_x, 0, min(4, w - col_x), h))
        work.blit(mask_surf, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        self._work_surf = work
        surface.blit(self._work_surf, self._work_surf.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)))
