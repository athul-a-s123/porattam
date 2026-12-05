"""Photoreal-inspired 2D textured game-art generator and parallax renderer for THARAVAADU."""

import math
import random
from typing import Dict, List, Optional, Tuple

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore[assignment]

import pygame
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from game.map import GameMap
from settings import SCREEN_HEIGHT, SCREEN_WIDTH


def _pil_to_surface(img: Image.Image) -> pygame.Surface:
    rgba = img.convert("RGBA")
    return pygame.image.fromstring(rgba.tobytes(), rgba.size, "RGBA").convert_alpha()


def _noise_grid_pil(w: int, h: int, scale: int, seed: int) -> Image.Image:
    rng = random.Random(seed)
    gw = max(2, w // max(2, scale) + 2)
    gh = max(2, h // max(2, scale) + 2)
    raw = bytes(rng.randrange(0, 256) for _ in range(gw * gh))
    return Image.frombytes("L", (gw, gh), raw).resize((w, h), Image.Resampling.BICUBIC)


def _shade_rgba_fallback(
    w: int,
    h: int,
    top_col: Tuple[int, int, int],
    bot_col: Tuple[int, int, int],
    mask: Image.Image,
    seed: int,
    scale: int = 16,
) -> Image.Image:
    grad_l = Image.linear_gradient("L").resize((w, h), Image.Resampling.BILINEAR)
    colored = ImageOps.colorize(grad_l, black=top_col, white=bot_col).convert("RGB")
    noise_l = _noise_grid_pil(w, h, scale, seed)
    noise_rgb = ImageOps.colorize(noise_l, black=(108, 108, 108), white=(148, 148, 148)).convert("RGB")
    blended = ImageChops.overlay(colored, noise_rgb).convert("RGBA")
    blended.putalpha(mask)
    return blended


def _noise_grid(w: int, h: int, scale: int, seed: int) -> "np.ndarray":
    """Smooth bilinear value-noise grid in [0, 1] for organic rock, bark, and foliage shading."""
    rng = np.random.default_rng(seed)
    gw = max(2, w // max(2, scale) + 2)
    gh = max(2, h // max(2, scale) + 2)
    coarse = rng.random((gh, gw), dtype=np.float32)
    # Resize via Pillow bilinear for ultra-fast smooth upscaling
    pil_n = Image.fromarray((coarse * 255).astype(np.uint8), mode="L").resize((w, h), Image.Resampling.BICUBIC)
    return np.asarray(pil_n, dtype=np.float32) / 255.0


class TharavaaduAssets:
    """Pre-rendered, richly shaded sprite & parallax layer cache for smooth 60 FPS gameplay."""

    def __init__(self) -> None:
        self.sky_surf = self._make_sky()
        self.clouds_surf = self._make_clouds_strip(2560, 360)
        self.far_hills_surf = self._make_mountain_strip(2600, 440, (112, 160, 156), (62, 108, 92), seed=11, peaks=6)
        self.mid_hills_surf = self._make_mountain_strip(2600, 390, (66, 120, 68), (30, 68, 38), seed=29, peaks=9, trees=True)
        self.bg_trees_surf = self._make_distant_treeline(2600, 290)

        self.coconut_trees = [self._make_coconut_tree(h, lean, seed) for h, lean, seed in [(300, -24, 1), (340, 26, 2), (265, 14, 3)]]
        self.banana_clumps = [self._make_banana_clump(170, 145, 1), self._make_banana_clump(180, 150, 2)]
        self.bushes = [self._make_bush(125, 64, 1), self._make_bush(100, 54, 2)]
        self.rocks = [self._make_boulder(92, 56, 1), self._make_boulder(126, 72, 2)]
        self.fg_foliage = self._make_foreground_foliage(SCREEN_WIDTH, 110)
        self.platform_tiles: Dict[Tuple[int, int, str], pygame.Surface] = {}

    def _make_sky(self) -> pygame.Surface:
        img = Image.new("RGB", (SCREEN_WIDTH, SCREEN_HEIGHT))
        draw = ImageDraw.Draw(img)
        stops = [
            (0.0, (52, 124, 206)),
            (0.38, (104, 174, 232)),
            (0.75, (186, 222, 244)),
            (1.0, (226, 240, 238)),
        ]
        for y in range(SCREEN_HEIGHT):
            t = y / max(1, SCREEN_HEIGHT - 1)
            col = stops[-1][1]
            for i in range(len(stops) - 1):
                t0, c0 = stops[i]
                t1, c1 = stops[i + 1]
                if t0 <= t <= t1:
                    u = (t - t0) / max(1e-5, t1 - t0)
                    col = tuple(int(c0[k] + (c1[k] - c0[k]) * u) for k in range(3))
                    break
            draw.line([(0, y), (SCREEN_WIDTH, y)], fill=col)

        # Warm sunlit atmospheric bloom (upper-center/right)
        sun = Image.new("RGBA", (SCREEN_WIDTH, SCREEN_HEIGHT), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(sun)
        sx, sy = 900, 125
        sdraw.ellipse((sx - 210, sy - 210, sx + 210, sy + 210), fill=(255, 246, 210, 55))
        sdraw.ellipse((sx - 85, sy - 85, sx + 85, sy + 85), fill=(255, 252, 232, 140))
        sun = sun.filter(ImageFilter.GaussianBlur(radius=28))
        return _pil_to_surface(Image.alpha_composite(img.convert("RGBA"), sun))

    def _make_clouds_strip(self, w: int, h: int) -> pygame.Surface:
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        rng = random.Random(14)
        for i in range(13):
            cx = int((i + 0.5) * (w / 13) + rng.randint(-45, 45))
            cy = rng.randint(78, 225)
            cw = rng.randint(200, 360)
            ch = rng.randint(56, 110)
            # Volumetric cloud puffs: cool blue-gray underside + warm bright sunlit crown
            for puff in range(9):
                u = (puff - 4) / 4.0
                px = cx + int(u * cw * 0.42)
                py = cy - int((1.0 - abs(u)) * ch * 0.35) + rng.randint(-6, 8)
                rx = int((cw * 0.24) * (1.0 - abs(u) * 0.42)) + rng.randint(4, 14)
                ry = int((ch * 0.48) * (1.0 - abs(u) * 0.35)) + rng.randint(4, 12)
                draw.ellipse((px - rx, py - ry + 14, px + rx, py + ry + 14), fill=(176, 198, 222, 115))
                draw.ellipse((px - rx, py - ry + 4, px + rx, py + ry + 4), fill=(236, 242, 248, 175))
                draw.ellipse((px - int(rx * 0.8), py - ry - 2, px + int(rx * 0.8), py + int(ry * 0.55)), fill=(255, 253, 246, 195))
        img = img.filter(ImageFilter.GaussianBlur(radius=7.5))
        return _pil_to_surface(img)

    def _make_mountain_strip(
        self,
        w: int,
        h: int,
        top_col: Tuple[int, int, int],
        bot_col: Tuple[int, int, int],
        seed: int,
        peaks: int,
        trees: bool = False,
        temple: bool = False,
    ) -> pygame.Surface:
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        rng = random.Random(seed)
        pts: List[Tuple[int, int]] = [(0, h)]
        steps = 128
        phases = [(rng.uniform(1.0, 4.0), rng.uniform(0, math.tau), rng.uniform(18, 68)) for _ in range(4)]
        peak_x, peak_y = w // 2, h
        for i in range(steps + 1):
            t = i / steps
            x = int(t * w)
            y_val = h * 0.46
            for freq_mul, phase, amp in phases:
                f = max(1, round(freq_mul * peaks * 0.35))
                y_val -= math.sin(t * math.tau * f + phase) * amp
            yv = int(max(36, min(h - 40, y_val)))
            pts.append((x, yv))
            if yv < peak_y and 350 < x < w - 350:
                peak_x, peak_y = x, yv
        pts.append((w, h))

        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).polygon(pts, fill=255)
        if np is not None:
            noise = _noise_grid(w, h, 22, seed)
            grad = np.zeros((h, w, 4), dtype=np.uint8)
            y_frac = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
            for c in range(3):
                base = top_col[c] + (bot_col[c] - top_col[c]) * y_frac
                shaded = np.clip(base + (noise - 0.5) * 26.0, 0, 255)
                grad[:, :, c] = shaded.astype(np.uint8)
            grad[:, :, 3] = np.asarray(mask, dtype=np.uint8)
            img = Image.fromarray(grad, mode="RGBA")
        else:
            img = _shade_rgba_fallback(w, h, top_col, bot_col, mask, seed, scale=22)
        draw = ImageDraw.Draw(img)

        if temple:
            # Distant hilltop Kerala temple / heritage manor silhouette in atmospheric mist
            tx, ty = peak_x, peak_y + 6
            mist_col = (158, 178, 172, 210)
            shadow_col = (118, 146, 140, 210)
            draw.rectangle((tx - 34, ty - 28, tx + 34, ty + 8), fill=mist_col)
            draw.polygon([(tx - 40, ty - 28), (tx, ty - 52), (tx + 40, ty - 28)], fill=shadow_col)
            draw.rectangle((tx - 16, ty - 62, tx + 16, ty - 48), fill=mist_col)
            draw.polygon([(tx - 20, ty - 62), (tx, ty - 84), (tx + 20, ty - 62)], fill=shadow_col)
            img = img.filter(ImageFilter.GaussianBlur(radius=1.5))
        elif trees:
            for i in range(1, len(pts) - 2):
                tx, ty = pts[i]
                for sub in range(4):
                    ox = tx + sub * 6
                    r = rng.randint(12, 22)
                    draw.ellipse((ox - r, ty - r + 6, ox + r, ty + r), fill=(32, 78, 42, 220))
                    draw.ellipse((ox - r + 2, ty - r + 2, ox + r - 5, ty + r - 7), fill=(86, 142, 68, 165))
            img = img.filter(ImageFilter.GaussianBlur(radius=0.8))
        else:
            img = img.filter(ImageFilter.GaussianBlur(radius=2.2))

        return _pil_to_surface(img)

    def _make_distant_treeline(self, w: int, h: int) -> pygame.Surface:
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        rng = random.Random(55)
        for x in range(0, w, 26):
            ch = rng.randint(70, 155)
            r = rng.randint(26, 48)
            cy = h - ch
            draw.rectangle((x - 5, cy, x + 5, h), fill=(32, 46, 28, 220))
            draw.ellipse((x - r, cy - r, x + r, cy + r), fill=(24, 60, 32, 240))
            draw.ellipse((x - int(r * 0.72), cy - int(r * 0.85), x + int(r * 0.5), cy + int(r * 0.35)), fill=(62, 118, 54, 195))
            draw.ellipse((x - int(r * 0.4), cy - int(r * 0.75), x + int(r * 0.3), cy - int(r * 0.1)), fill=(104, 156, 72, 130))
        draw.rectangle((0, h - 68, w, h), fill=(18, 44, 24, 255))
        return _pil_to_surface(img)

    def _make_coconut_tree(self, height: int, lean: int, seed: int) -> pygame.Surface:
        w = 260
        h = height + 90
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        base_x = w // 2 - lean // 2
        base_y = h - 4
        top_x = w // 2 + lean
        top_y = 82

        # Curved ringed bark trunk with warm sunlit left edge and deep shadow right edge
        segs = 24
        for i in range(segs):
            t0 = i / segs
            t1 = (i + 1) / segs
            x0 = base_x + (top_x - base_x) * (t0 ** 1.2)
            y0 = base_y + (top_y - base_y) * t0
            x1 = base_x + (top_x - base_x) * (t1 ** 1.2)
            y1 = base_y + (top_y - base_y) * t1
            thick = max(7, int(20 * (1.0 - t0 * 0.52)))
            col = (94, 70, 50, 255) if i % 2 == 0 else (76, 56, 38, 255)
            draw.line([(x0, y0), (x1, y1)], fill=col, width=thick)
            draw.line([(x0 - thick * 0.25, y0), (x1 - thick * 0.25, y1)], fill=(144, 116, 84, 215), width=max(2, thick // 3))

        # Coconuts cluster under crown
        for ox, oy in [(-10, 8), (9, 9), (0, 14), (-4, 4)]:
            draw.ellipse((top_x + ox - 8, top_y + oy - 8, top_x + ox + 8, top_y + oy + 8), fill=(72, 58, 28, 255))
            draw.ellipse((top_x + ox - 5, top_y + oy - 6, top_x + ox + 2, top_y + oy + 1), fill=(122, 108, 48, 255))

        # Back dark fronds + Front sunlit golden-green arching fronds
        rng = random.Random(seed * 91)
        frond_angles = [-165, -138, -108, -76, -42, -14, 14, 44, 134, 158, 178]
        for idx, ang_deg in enumerate(frond_angles):
            ang = math.radians(ang_deg + rng.uniform(-5, 5))
            length = 92 + (idx % 3) * 14
            is_front = idx % 2 == 1
            col_dark = (34, 82, 32, 250)
            col_mid = (66, 126, 46, 250)
            col_sun = (128, 176, 68, 240)
            pts_spine = []
            for s in range(11):
                u = s / 10.0
                fx = top_x + math.cos(ang) * length * u
                droop = (u ** 1.85) * 44.0
                fy = top_y + math.sin(ang) * length * 0.58 * u + droop
                pts_spine.append((fx, fy))
            draw.line(pts_spine, fill=(96, 122, 58, 255) if is_front else col_dark, width=3)
            for s in range(1, len(pts_spine)):
                lx, ly = pts_spine[s]
                u = s / 10.0
                leaf_len = 28 * math.sin(u * math.pi) + 6
                side = 1 if math.cos(ang) >= 0 else -1
                lcol = col_sun if (is_front and s % 2 == 0) else (col_mid if is_front else col_dark)
                draw.polygon(
                    [(lx, ly), (lx + side * 6, ly + leaf_len), (lx - side * 4, ly + leaf_len * 0.78)],
                    fill=lcol,
                )

        return _pil_to_surface(img)

    def _make_banana_clump(self, w: int, h: int, variant: int) -> pygame.Surface:
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        cx = w // 2
        stems = [(-14, h - 72), (0, h - 86), (16, h - 68)]
        for sx_off, sy_top in stems:
            draw.polygon(
                [(cx + sx_off - 7, h - 2), (cx + sx_off + 7, h - 2), (cx + sx_off + 3, sy_top), (cx + sx_off - 3, sy_top)],
                fill=(66, 104, 40, 255),
            )
            draw.line([(cx + sx_off - 3, h - 2), (cx + sx_off - 2, sy_top)], fill=(116, 162, 68, 220), width=2)

        leaf_specs = [
            (-68, -12, 22),
            (-48, -50, 19),
            (-10, -68, 16),
            (44, -48, 19),
            (70, -10, 22),
        ]
        for idx, (dx, dy, half_w) in enumerate(leaf_specs):
            pts_top, pts_bot = [], []
            for s in range(10):
                u = s / 9.0
                lx = cx + dx * u
                arch = -abs(dy) * math.sin(u * math.pi * 0.72) + (u ** 2) * 30
                ly = (h - 76) + arch
                spread = half_w * math.sin(u * math.pi)
                pts_top.append((lx, ly - spread * 0.45))
                pts_bot.append((lx, ly + spread * 0.85))
            poly = pts_top + list(reversed(pts_bot))
            col = (108, 164, 52, 248) if (idx + variant) % 2 == 0 else (64, 128, 38, 248)
            draw.polygon(poly, fill=col)
            mid_pts = [((pts_top[k][0] + pts_bot[k][0]) * 0.5, (pts_top[k][1] + pts_bot[k][1]) * 0.5) for k in range(len(pts_top))]
            draw.line(mid_pts, fill=(166, 212, 92, 220), width=2)
        return _pil_to_surface(img)

    def _make_bush(self, w: int, h: int, variant: int) -> pygame.Surface:
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        rng = random.Random(200 + variant)
        for _ in range(22):
            r = rng.randint(10, 20)
            bx = rng.randint(r, w - r)
            by = rng.randint(r, h - r // 3)
            draw.ellipse((bx - r, by - r, bx + r, by + r), fill=(24, 62, 26, 240))
            draw.ellipse((bx - r + 2, by - r + 1, bx + r - 3, by + r - 5), fill=(52, 114, 42, 225))
            draw.ellipse((bx - r // 2, by - r + 2, bx + r // 2, by), fill=(104, 162, 62, 175))
        return _pil_to_surface(img)

    def _make_boulder(self, w: int, h: int, variant: int) -> pygame.Surface:
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        pts = [(6, h - 2), (10, int(h * 0.44)), (int(w * 0.32), 8), (int(w * 0.68), 6), (w - 8, int(h * 0.45)), (w - 4, h - 2)]
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).polygon(pts, fill=255)
        if np is not None:
            n = _noise_grid(w, h, 8, 50 + variant)
            arr = np.zeros((h, w, 4), dtype=np.uint8)
            y_f = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
            shade = 1.15 - y_f * 0.45 + (n - 0.5) * 0.35
            arr[:, :, 0] = np.clip(98 * shade, 0, 255).astype(np.uint8)
            arr[:, :, 1] = np.clip(90 * shade, 0, 255).astype(np.uint8)
            arr[:, :, 2] = np.clip(78 * shade, 0, 255).astype(np.uint8)
            arr[:, :, 3] = np.asarray(mask, dtype=np.uint8)
            img = Image.fromarray(arr, mode="RGBA")
        else:
            img = _shade_rgba_fallback(w, h, (112, 102, 88), (68, 62, 54), mask, 50 + variant, scale=8)
        draw = ImageDraw.Draw(img)
        # Mossy sunlit top cap
        draw.chord((int(w * 0.16), 4, int(w * 0.84), int(h * 0.48)), start=180, end=360, fill=(76, 134, 48, 235))
        return _pil_to_surface(img)

    def _make_foreground_foliage(self, w: int, h: int) -> pygame.Surface:
        """Dark silhouetted tropical leaves along bottom screen corners for cinematic depth."""
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        rng = random.Random(77)
        for side_x in list(range(0, 320, 36)) + list(range(w - 320, w + 20, 36)):
            ang = rng.uniform(-1.35, -0.35) if side_x < w // 2 else rng.uniform(-2.75, -1.75)
            length = rng.randint(58, 108)
            ex = side_x + math.cos(ang) * length
            ey = h + math.sin(ang) * length
            draw.polygon(
                [(side_x - 14, h), (ex, ey), (side_x + 14, h)],
                fill=(14, 34, 16, 220),
            )
        img = img.filter(ImageFilter.GaussianBlur(radius=1.2))
        return _pil_to_surface(img)

    def get_platform_surface(self, w: int, h: int, style: str) -> pygame.Surface:
        """Cache and return textured craggy mossy rock or wooden railing bridge surfaces."""
        key = (w, h, style)
        if key in self.platform_tiles:
            return self.platform_tiles[key]

        if style == "bridge":
            # Extra 24px above bridge top for wooden railing posts & hand rail
            rail_h = 24
            img = Image.new("RGBA", (w, h + rail_h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            # Wooden railing posts & rails
            draw.rectangle((0, 4, w, 9), fill=(138, 96, 58, 255), outline=(68, 44, 24, 255))
            draw.rectangle((0, 14, w, 17), fill=(116, 78, 46, 255))
            for px in range(8, w - 6, 30):
                draw.rectangle((px, 0, px + 6, rail_h + 2), fill=(124, 84, 48, 255), outline=(64, 40, 22, 255))
            # Thick timber deck
            draw.rectangle((0, rail_h, w, rail_h + h), fill=(118, 78, 42, 255), outline=(56, 34, 18, 255))
            for x in range(0, w, 18):
                draw.rectangle((x, rail_h + 2, min(w - 1, x + 15), rail_h + 11), fill=(154, 106, 62, 255))
            surf = _pil_to_surface(img)
            self.platform_tiles[key] = surf
            return surf

        # Sculpted craggy rock with mossy green grass overhang
        overhang = 8
        total_h = h + overhang
        img = Image.new("RGBA", (w, total_h), (0, 0, 0, 0))
        rng = random.Random(w * 37 + h)

        # Jagged bottom/side crag mask so platforms don't look like plain rectangles
        mask = Image.new("L", (w, total_h), 0)
        mdraw = ImageDraw.Draw(mask)
        poly = [(2, overhang + 4), (w - 2, overhang + 4)]
        if h >= 36 and w <= 1200:
            poly.append((w - 6, total_h - 6))
            steps = max(4, w // 44)
            for s in range(steps - 1, 0, -1):
                px = int(w * (s / steps))
                py = total_h - rng.randint(2, min(14, max(4, h // 4)))
                poly.append((px, py))
            poly.append((6, total_h - 6))
        else:
            poly.extend([(w - 2, total_h), (2, total_h)])
        mdraw.polygon(poly, fill=255)

        if np is not None:
            n_coarse = _noise_grid(w, total_h, 16, w + h)
            n_fine = _noise_grid(w, total_h, 5, w * 3 + h)
            arr = np.zeros((total_h, w, 4), dtype=np.uint8)
            yf = np.linspace(0.0, 1.0, total_h, dtype=np.float32)[:, None]
            # Top-down sunlit illumination fading into deep rocky shadow underneath
            light = 1.24 - yf * 0.58 + (n_coarse - 0.5) * 0.48 + (n_fine - 0.5) * 0.24
            arr[:, :, 0] = np.clip(92 * light, 18, 255).astype(np.uint8)
            arr[:, :, 1] = np.clip(80 * light, 16, 255).astype(np.uint8)
            arr[:, :, 2] = np.clip(64 * light, 12, 255).astype(np.uint8)
            arr[:, :, 3] = np.asarray(mask, dtype=np.uint8)
            img = Image.fromarray(arr, mode="RGBA")
        else:
            img = _shade_rgba_fallback(w, total_h, (112, 98, 78), (58, 50, 40), mask, w + h, scale=12)
        draw = ImageDraw.Draw(img)

        # Rock facet cracks & moss patches
        for _ in range(max(4, w // 38)):
            cx = rng.randint(8, max(12, w - 16))
            cy = rng.randint(overhang + 12, max(overhang + 16, total_h - 8))
            cw = rng.randint(14, 34)
            ch = rng.randint(8, 18)
            draw.polygon([(cx, cy), (cx + cw // 2, cy - ch // 2), (cx + cw, cy + 2), (cx + cw // 2, cy + ch // 2)], fill=(48, 42, 34, 110))
            if rng.random() < 0.45:
                draw.ellipse((cx, cy - 3, cx + cw // 2, cy + 5), fill=(68, 118, 44, 120))

        # Shadow lip right under grass overhang
        draw.rectangle((2, overhang + 8, w - 2, min(total_h - 1, overhang + 14)), fill=(22, 26, 18, 145))

        # Thick lush sunlit grass mat + hanging grass blades along top
        grass_bot = overhang + min(12, max(6, h // 4))
        draw.rounded_rectangle((0, 3, w, grass_bot), radius=5, fill=(56, 118, 38, 255))
        draw.rectangle((2, 3, w - 2, overhang + 3), fill=(114, 178, 56, 255))
        for gx in range(2, w - 4, 8):
            blade_h = rng.randint(4, 10)
            bcol = (132, 194, 68, 255) if rng.random() < 0.5 else (66, 134, 44, 255)
            draw.polygon([(gx, 6), (gx + 3, 6 - rng.randint(2, 5)), (gx + 6, 6)], fill=bcol)
            draw.polygon([(gx, grass_bot - 2), (gx + 4, grass_bot + blade_h), (gx + 8, grass_bot - 2)], fill=(56, 118, 38, 255))

        surf = _pil_to_surface(img)
        self.platform_tiles[key] = surf
        return surf


class TharavaaduRenderer:
    """Renders parallax Kerala scenery, animated waterfalls/streams, platforms, and props."""

    def __init__(self) -> None:
        self.assets = TharavaaduAssets()

    def draw_environment(
        self,
        surface: pygame.Surface,
        game_map: GameMap,
        cam_x: float,
        cam_y: float,
        time_sec: float,
    ) -> None:
        # 1. Bright tropical sky + sun (scales smoothly when player scopes out)
        view_w, view_h = surface.get_size()
        if (view_w, view_h) == (SCREEN_WIDTH, SCREEN_HEIGHT):
            surface.blit(self.assets.sky_surf, (0, 0))
        else:
            scaled_sky = pygame.transform.smoothscale(self.assets.sky_surf, (view_w, view_h))
            surface.blit(scaled_sky, (0, 0))

        # 2. Volumetric parallax clouds
        self._blit_tiled_x(surface, self.assets.clouds_surf, cam_x * 0.08 + time_sec * 7.0, 12 - cam_y * 0.04)

        # 3. Misty far mountains
        self._blit_tiled_x(surface, self.assets.far_hills_surf, cam_x * 0.16, view_h - 430 - cam_y * 0.12)

        # 4. Mid-ground forest-covered hills
        self._blit_tiled_x(surface, self.assets.mid_hills_surf, cam_x * 0.30, view_h - 360 - cam_y * 0.18)

        # 5. Deep tropical treeline & undergrowth
        tree_y = view_h - 275 - cam_y * 0.25
        self._blit_tiled_x(surface, self.assets.bg_trees_surf, cam_x * 0.48, tree_y)
        fill_y = int(tree_y + self.assets.bg_trees_surf.get_height() - 6)
        if fill_y < view_h:
            pygame.draw.rect(surface, (18, 44, 24), (0, fill_y, view_w, view_h - fill_y))

        # 6. Animated cascading waterfalls & reflective river pools
        self._draw_water_features(surface, game_map, cam_x, cam_y, time_sec)

        # 7. Natural tropical flora & boulders (coconut palms, banana plants, bushes, rocks)
        for prop in getattr(game_map, "decorations", []):
            self._draw_decoration(surface, prop, cam_x, cam_y)

        # 8. Solid playable craggy rock & grass terrain platforms
        hidden_ids = getattr(game_map, "invisible_collision_indices", set())
        for idx, plat in enumerate(game_map.platforms):
            if idx in hidden_ids:
                continue
            rx = int(plat.x - cam_x)
            ry = int(plat.y - cam_y)
            rw = int(plat.w)
            rh = int(plat.h)
            if rx + rw < -40 or rx > view_w + 40 or ry + rh < -40 or ry > view_h + 40:
                continue
            if plat.h > 400 and (plat.x == 0 or plat.right >= game_map.width):
                continue
            if plat.y == 0 and plat.w >= game_map.width:
                continue
            tile = self.assets.get_platform_surface(rw, rh, "grass_rock")
            surface.blit(tile, (rx, ry - 8))

        # 9. Soft foreground silhouette leaves at very bottom edges (only when unscoped)
        if view_w == SCREEN_WIDTH:
            surface.blit(self.assets.fg_foliage, (0, view_h - self.assets.fg_foliage.get_height()))

    def _blit_tiled_x(self, surface: pygame.Surface, strip: pygame.Surface, scroll_x: float, y: float) -> None:
        view_w = surface.get_width()
        sw = strip.get_width()
        start_x = -(int(scroll_x) % sw)
        x = start_x
        while x < view_w:
            surface.blit(strip, (x, int(y)))
            x += sw

    def _draw_water_features(
        self,
        surface: pygame.Surface,
        game_map: GameMap,
        cam_x: float,
        cam_y: float,
        time_sec: float,
    ) -> None:
        view_w = surface.get_width()
        for wx, wy_top, ww, wy_bot in getattr(game_map, "waterfalls", []):
            sx = int(wx - cam_x)
            if sx + ww < -80 or sx > view_w + 80:
                continue
            sy1 = int(wy_top - cam_y)
            sy2 = int(wy_bot - cam_y)
            wh = max(12, sy2 - sy1)
            fall = pygame.Surface((ww, wh), pygame.SRCALPHA)
            pygame.draw.rect(fall, (84, 178, 218, 175), (0, 0, ww, wh), border_radius=10)
            for strand in range(5, ww - 4, 8):
                offset = int((time_sec * 250 + strand * 23) % 38)
                col = (242, 250, 255, 200) if strand % 2 == 1 else (186, 232, 248, 175)
                for y in range(offset - 38, wh, 38):
                    pygame.draw.line(fall, col, (strand, max(0, y)), (strand, min(wh, y + 22)), 3)
            surface.blit(fall, (sx, sy1))
            mist_r = 26 + int(math.sin(time_sec * 8.0) * 4)
            pygame.draw.ellipse(surface, (234, 248, 255), (sx - 18, sy2 - 16, ww + 36, mist_r))

        for rx, ry, rw, rh in getattr(game_map, "rivers", []):
            sx = int(rx - cam_x)
            sy = int(ry - cam_y)
            if sx + rw < -40 or sx > view_w + 40:
                continue
            water = pygame.Surface((rw, rh), pygame.SRCALPHA)
            pygame.draw.rect(water, (28, 102, 134, 225), (0, 0, rw, rh))
            pygame.draw.rect(water, (74, 158, 188, 170), (0, 0, rw, 10))
            for i in range(0, rw, 44):
                wave_x = (i + int(time_sec * 48)) % rw
                pygame.draw.line(water, (212, 242, 255, 160), (wave_x, 10), (min(rw, wave_x + 24), 10), 2)
            surface.blit(water, (sx, sy))

    def _draw_decoration(self, surface: pygame.Surface, prop: Tuple[str, float, float, int], cam_x: float, cam_y: float) -> None:
        view_w, view_h = surface.get_size()
        kind, wx, wy, variant = prop
        sx = int(wx - cam_x)
        sy = int(wy - cam_y)
        if sx < -480 or sx > view_w + 480 or sy < -440 or sy > view_h + 440:
            return

        if kind == "coconut":
            spr = self.assets.coconut_trees[variant % len(self.assets.coconut_trees)]
            surface.blit(spr, (sx - spr.get_width() // 2, sy - spr.get_height()))
        elif kind == "banana":
            spr = self.assets.banana_clumps[variant % len(self.assets.banana_clumps)]
            surface.blit(spr, (sx - spr.get_width() // 2, sy - spr.get_height()))
        elif kind == "bush":
            spr = self.assets.bushes[variant % len(self.assets.bushes)]
            surface.blit(spr, (sx - spr.get_width() // 2, sy - spr.get_height()))
        elif kind == "rock":
            spr = self.assets.rocks[variant % len(self.assets.rocks)]
            surface.blit(spr, (sx - spr.get_width() // 2, sy - spr.get_height()))


_THARAVAADU_RENDERER: List[TharavaaduRenderer] = []


def get_tharavaadu_renderer() -> TharavaaduRenderer:
    if not _THARAVAADU_RENDERER:
        _THARAVAADU_RENDERER.append(TharavaaduRenderer())
    return _THARAVAADU_RENDERER[0]


def reset_tharavaadu_renderer() -> None:
    _THARAVAADU_RENDERER.clear()
