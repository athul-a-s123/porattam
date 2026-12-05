"""Modern tactical UI design system: animated backdrop, glass cards, buttons, inputs, and map previews."""

import math
import random
from typing import Callable, Optional, Tuple

import pygame

from game.map import GameMap, build_map
from settings import (
    COLOR_ACCENT,
    COLOR_ACCENT_HOVER,
    COLOR_BG,
    COLOR_BG_ALT,
    COLOR_BORDER,
    COLOR_CRIMSON,
    COLOR_PANEL,
    COLOR_PANEL_HOVER,
    COLOR_PANEL_LIGHT,
    COLOR_PRIMARY,
    COLOR_TEXT,
    COLOR_TEXT_DIM,
)


class AnimatedBackdrop:
    """Modern dark tactical backdrop with gradient sky, subtle grid, radial glow, and drifting embers."""

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self._base = self._build_base_surface()
        rng = random.Random(108)
        self._embers = [
            [
                rng.uniform(0, width),
                rng.uniform(0, height),
                rng.uniform(14.0, 42.0),
                rng.uniform(1.5, 3.6),
                rng.choice([COLOR_ACCENT, COLOR_PRIMARY, (255, 196, 86)]),
            ]
            for _ in range(34)
        ]

    def _build_base_surface(self) -> pygame.Surface:
        surf = pygame.Surface((self.width, self.height))
        bands = 36
        band_h = self.height // bands + 1
        for i in range(bands):
            t = i / max(1, bands - 1)
            col = (
                int(COLOR_BG[0] + (COLOR_BG_ALT[0] - COLOR_BG[0]) * t),
                int(COLOR_BG[1] + (COLOR_BG_ALT[1] - COLOR_BG[1]) * t),
                int(COLOR_BG[2] + (COLOR_BG_ALT[2] - COLOR_BG[2]) * t),
            )
            pygame.draw.rect(surf, col, (0, i * band_h, self.width, band_h))

        # Subtle tactical grid overlay
        grid = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        for x in range(0, self.width, 48):
            pygame.draw.line(grid, (255, 255, 255, 10), (x, 0), (x, self.height), 1)
        for y in range(0, self.height, 48):
            pygame.draw.line(grid, (255, 255, 255, 10), (0, y), (self.width, y), 1)

        # Soft ambient corner radial glows
        glow_l = pygame.Surface((600, 600), pygame.SRCALPHA)
        for r in range(280, 20, -25):
            alpha = int(14 * (1 - r / 290))
            pygame.draw.circle(glow_l, (*COLOR_ACCENT, alpha), (300, 300), r)
        grid.blit(glow_l, (-160, -120))

        glow_r = pygame.Surface((600, 600), pygame.SRCALPHA)
        for r in range(280, 20, -25):
            alpha = int(14 * (1 - r / 290))
            pygame.draw.circle(glow_r, (*COLOR_PRIMARY, alpha), (300, 300), r)
        grid.blit(glow_r, (self.width - 420, self.height - 420))

        surf.blit(grid, (0, 0))
        return surf

    def draw(self, surface: pygame.Surface, time_sec: float) -> None:
        surface.blit(self._base, (0, 0))
        for ember in self._embers:
            ex = (ember[0] + math.sin(time_sec * 0.9 + ember[1] * 0.02) * 18.0) % self.width
            ey = (ember[1] - time_sec * ember[2]) % self.height
            rad = int(ember[3])
            pygame.draw.circle(surface, ember[4], (int(ex), int(ey)), rad)


class Button:
    """Modern rounded tactical button with drop shadow, smooth hover glow, and accent bar."""

    def __init__(
        self,
        rect: Tuple[int, int, int, int],
        label: str,
        callback: Optional[Callable[[], None]] = None,
        bg_color: Tuple[int, int, int] = COLOR_PANEL_LIGHT,
        hover_color: Tuple[int, int, int] = COLOR_PANEL_HOVER,
        accent: bool = False,
        danger: bool = False,
        enabled: bool = True,
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.label = label
        self.callback = callback
        self.accent = accent
        self.danger = danger
        if accent:
            self.bg_color = (228, 116, 24)
            self.hover_color = (248, 142, 46)
            self.text_color = (255, 255, 255)
        elif danger:
            self.bg_color = (150, 44, 52)
            self.hover_color = (188, 58, 66)
            self.text_color = (255, 255, 255)
        else:
            self.bg_color = (56, 136, 52) if bg_color == COLOR_PANEL_LIGHT else bg_color
            self.hover_color = (78, 168, 72) if hover_color == COLOR_PANEL_HOVER else hover_color
            self.text_color = COLOR_TEXT
        self.enabled = enabled
        self.hovered = False
        self._hover_anim = 0.0

    def handle_event(self, event: pygame.event.Event) -> bool:
        if not self.enabled:
            self.hovered = False
            return False
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                if self.callback:
                    self.callback()
                return True
        return False

    def draw(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        self.hovered = self.enabled and self.rect.collidepoint(pygame.mouse.get_pos())
        target = 1.0 if self.hovered else 0.0
        self._hover_anim += (target - self._hover_anim) * 0.25

        draw_rect = self.rect.move(0, -1 if self.hovered else 0)
        ch = min(14, max(6, draw_rect.h // 3))
        pts = [
            (draw_rect.x + ch, draw_rect.y),
            (draw_rect.right, draw_rect.y),
            (draw_rect.right, draw_rect.bottom - ch),
            (draw_rect.right - ch, draw_rect.bottom),
            (draw_rect.x, draw_rect.bottom),
            (draw_rect.x, draw_rect.y + ch),
        ]
        sh_pts = [(px + 2, py + 4) for px, py in pts]
        pygame.draw.polygon(surface, (4, 4, 10), sh_pts)

        if not self.enabled:
            color = (34, 38, 52)
            tcol = (112, 120, 142)
            border_col = (56, 66, 88)
            rim_col = (68, 76, 98)
        else:
            t = self._hover_anim
            color = (
                int(self.bg_color[0] + (self.hover_color[0] - self.bg_color[0]) * t),
                int(self.bg_color[1] + (self.hover_color[1] - self.bg_color[1]) * t),
                int(self.bg_color[2] + (self.hover_color[2] - self.bg_color[2]) * t),
            )
            tcol = self.text_color
            if self.accent:
                border_col = (255, 214, 138) if self.hovered else (26, 18, 10)
                rim_col = (255, 194, 114)
            elif self.danger:
                border_col = (255, 154, 162) if self.hovered else (32, 16, 20)
                rim_col = (224, 114, 124)
            else:
                border_col = (174, 244, 164) if self.hovered else (16, 30, 18)
                rim_col = (138, 226, 126)

        pygame.draw.polygon(surface, color, pts)
        bot_c = tuple(max(0, c - 24) for c in color)
        mid_y = float(draw_rect.centery)
        bot_pts = []
        for i in range(len(pts)):
            p1 = pts[i]
            p2 = pts[(i + 1) % len(pts)]
            in1 = p1[1] >= mid_y
            in2 = p2[1] >= mid_y
            if in1:
                bot_pts.append(p1)
            if in1 != in2 and abs(p2[1] - p1[1]) > 1e-6:
                t = (mid_y - p1[1]) / (p2[1] - p1[1])
                bot_pts.append((p1[0] + t * (p2[0] - p1[0]), mid_y))
        if len(bot_pts) >= 3:
            pygame.draw.polygon(surface, bot_c, bot_pts)
        pygame.draw.line(surface, rim_col, (draw_rect.x + ch + 3, draw_rect.y + 2), (draw_rect.right - 3, draw_rect.y + 2), 2)
        pygame.draw.polygon(surface, border_col, pts, width=2)

        txt_sh = font.render(self.label, True, (16, 20, 32))
        surface.blit(txt_sh, txt_sh.get_rect(center=(draw_rect.centerx + 1, draw_rect.centery + 2)))
        txt = font.render(self.label, True, tcol)
        surface.blit(txt, txt.get_rect(center=draw_rect.center))


class TextInput:
    """Modern sleek text input with label support, focus border glow, and blinking caret."""

    def __init__(
        self,
        rect: Tuple[int, int, int, int],
        placeholder: str = "",
        initial: str = "",
        max_len: int = 24,
        password: bool = False,
        label: str = "",
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.placeholder = placeholder
        self.text = initial
        self.max_len = max_len
        self.password = password
        self.label = label
        self.active = False

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.active = self.rect.collidepoint(event.pos)
            return self.active
        if event.type == pygame.KEYDOWN and self.active:
            if event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
                return True
            if event.key in (pygame.K_RETURN, pygame.K_TAB, pygame.K_ESCAPE):
                return False
            if event.unicode and len(self.text) < self.max_len and ord(event.unicode) >= 32:
                self.text += event.unicode
                return True
        return False

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        label_font: Optional[pygame.font.Font] = None,
        time_sec: float = 0.0,
    ) -> None:
        if self.label and label_font:
            lbl = label_font.render(self.label, True, COLOR_TEXT_DIM)
            surface.blit(lbl, (self.rect.x + 2, self.rect.y - 22))

        bg_col = (14, 19, 30) if not self.active else (17, 24, 38)
        pygame.draw.rect(surface, bg_col, self.rect, border_radius=9)
        border = (246, 130, 28) if self.active else (74, 136, 72)
        pygame.draw.rect(surface, border, self.rect, width=2 if self.active else 1, border_radius=9)

        if self.text:
            shown = "•" * len(self.text) if self.password else self.text
            col = COLOR_TEXT
        else:
            shown = self.placeholder
            col = (102, 118, 144)

        surf = font.render(shown, True, col)
        clip = self.rect.inflate(-20, -8)
        surface.set_clip(clip)
        tx = self.rect.x + 14
        ty = self.rect.centery - surf.get_height() // 2
        surface.blit(surf, (tx, ty))

        if self.active and int(time_sec * 2.2) % 2 == 0:
            caret_x = tx + (surf.get_width() if self.text else 0) + 2
            pygame.draw.line(
                surface,
                (246, 130, 28),
                (caret_x, self.rect.y + 10),
                (caret_x, self.rect.bottom - 10),
                2,
            )
        surface.set_clip(None)


def draw_panel(
    surface: pygame.Surface,
    rect: Tuple[int, int, int, int],
    title: Optional[str] = None,
    title_font: Optional[pygame.font.Font] = None,
    accent_color: Tuple[int, int, int] = COLOR_ACCENT,
) -> pygame.Rect:
    """Draw a modern frosted glass tactical card with drop shadow and specular rim."""
    r = pygame.Rect(rect)

    # Soft elevated shadow
    shadow = pygame.Surface((r.w + 16, r.h + 18), pygame.SRCALPHA)
    pygame.draw.rect(shadow, (0, 0, 0, 120), (8, 10, r.w, r.h), border_radius=16)
    surface.blit(shadow, (r.x - 8, r.y - 6))

    # Translucent deep tactical panel
    card = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
    pygame.draw.rect(card, (14, 12, 26, 228), (0, 0, r.w, r.h), border_radius=12)
    pygame.draw.line(card, (138, 226, 126, 72), (12, 2), (r.w - 12, 2), 1)
    surface.blit(card, r.topleft)

    pygame.draw.rect(surface, (74, 146, 72), r, width=2, border_radius=12)

    if title and title_font:
        pygame.draw.rect(surface, (246, 130, 28) if accent_color == COLOR_ACCENT else accent_color, (r.x + 18, r.y + 18, 5, 22), border_radius=2)
        t = title_font.render(title, True, (248, 250, 255))
        surface.blit(t, (r.x + 30, r.y + 14))
        pygame.draw.line(surface, (58, 106, 58), (r.x + 18, r.y + 52), (r.right - 18, r.y + 52), 1)
    return r


def draw_pill(
    surface: pygame.Surface,
    pos: Tuple[int, int],
    text: str,
    font: pygame.font.Font,
    bg_color: Tuple[int, int, int],
    text_color: Tuple[int, int, int] = COLOR_TEXT,
    border_color: Optional[Tuple[int, int, int]] = None,
) -> pygame.Rect:
    """Draw a compact pill status badge."""
    txt = font.render(text, True, text_color)
    r = pygame.Rect(pos[0], pos[1], txt.get_width() + 20, txt.get_height() + 8)
    pygame.draw.rect(surface, bg_color, r, border_radius=999)
    if border_color:
        pygame.draw.rect(surface, border_color, r, width=1, border_radius=999)
    surface.blit(txt, txt.get_rect(center=r.center))
    return r


_MAP_PREVIEW_CACHE: dict = {}


def draw_map_preview(surface: pygame.Surface, map_key: str, rect: Tuple[int, int, int, int]) -> None:
    """Render and cache a clean mini architectural preview of a GameMap's platforms and palette."""
    r = pygame.Rect(rect)
    cache_key = (map_key, r.w, r.h)
    if cache_key in _MAP_PREVIEW_CACHE:
        surface.blit(_MAP_PREVIEW_CACHE[cache_key], r.topleft)
        return

    gmap: GameMap = build_map(map_key)

    preview = pygame.Surface((r.w, r.h))
    bands = 16
    bh = r.h // bands + 1
    for i in range(bands):
        t = i / max(1, bands - 1)
        col = (
            int(gmap.bg_top[0] + (gmap.bg_bottom[0] - gmap.bg_top[0]) * t),
            int(gmap.bg_top[1] + (gmap.bg_bottom[1] - gmap.bg_top[1]) * t),
            int(gmap.bg_top[2] + (gmap.bg_bottom[2] - gmap.bg_top[2]) * t),
        )
        pygame.draw.rect(preview, col, (0, i * bh, r.w, bh))

    sx = r.w / gmap.width
    sy = r.h / gmap.height
    for wx, wy1, ww, wy2 in gmap.waterfalls:
        pygame.draw.rect(preview, (124, 214, 242), (int(wx * sx), int(wy1 * sy), max(2, int(ww * sx)), max(3, int((wy2 - wy1) * sy))))
    for rx, ry, rw, rh in gmap.rivers:
        pygame.draw.rect(preview, (44, 152, 194), (int(rx * sx), int(ry * sy), max(3, int(rw * sx)), max(2, int(rh * sy))))

    for idx, plat in enumerate(gmap.platforms):
        pr = pygame.Rect(
            int(plat.x * sx),
            int(plat.y * sy),
            max(2, int(plat.w * sx)),
            max(2, int(plat.h * sy)),
        )
        if idx in gmap.bridge_indices:
            pygame.draw.rect(preview, (148, 98, 52), pr)
        else:
            pygame.draw.rect(preview, gmap.platform_fill, pr)
            pygame.draw.rect(preview, gmap.platform_edge, (pr.x, pr.y, pr.w, max(1, min(2, pr.h))))

    for pk in gmap.pickups:
        pygame.draw.circle(preview, gmap.accent_color, (int(pk.x * sx), int(pk.y * sy)), 2)

    # Rounded mask blit
    mask = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, r.w, r.h), border_radius=10)
    masked = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
    masked.blit(preview, (0, 0))
    masked.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    pygame.draw.rect(masked, gmap.accent_color, (0, 0, r.w, r.h), width=1, border_radius=10)
    _MAP_PREVIEW_CACHE[cache_key] = masked
    surface.blit(masked, r.topleft)
