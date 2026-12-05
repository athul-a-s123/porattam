"""Mini Militia style 3D-shaded floating powerups (health, 1-min unlimited jetpack, and weapons)."""

import math
from typing import Dict, List, Optional, Tuple

import pygame
from PIL import Image, ImageDraw

from game.map import PickupNode
from settings import COLOR_ACCENT, COLOR_DANGER, COLOR_TEXT, SCREEN_HEIGHT, SCREEN_WIDTH, WEAPONS


def _pil_to_surface(img: Image.Image) -> pygame.Surface:
    rgba = img.convert("RGBA")
    return pygame.image.fromstring(rgba.tobytes(), rgba.size, "RGBA").convert_alpha()


def _weapon_badge(weapon_key: str) -> str:
    return {
        "pistol": "M9",
        "deagle": "DEAGLE",
        "m4": "M4A1",
        "rifle": "AK-47",
        "smg": "MP5/UZI",
        "shotgun": "SPAS-12",
        "sniper": "SNIPER",
    }.get(weapon_key, weapon_key.upper())


class Powerup3DRenderer:
    """Builds and caches supersampled 3D-shaded sprites for Mini Militia style map powerups."""

    def __init__(self) -> None:
        self._cache: Dict[str, pygame.Surface] = {}

    def get_sprite(self, kind: str, value: str) -> pygame.Surface:
        cache_key = f"{kind}:{value}" if kind == "weapon" else kind
        if cache_key in self._cache:
            return self._cache[cache_key]

        if kind == "health":
            surf = self._build_health_3d()
        elif kind == "jetpack_boost":
            surf = self._build_jetpack_boost_3d()
        else:
            surf = self._build_weapon_3d(value)
        self._cache[cache_key] = surf
        return surf

    def _build_health_3d(self) -> pygame.Surface:
        # 2x supersampled isometric 3D beveled medkit (104x104 -> 52x52)
        W, H = 104, 104
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        outline = (16, 20, 28, 255)

        # Soft green-emerald glow halo behind kit
        d.ellipse((10, 14, 94, 94), fill=(58, 224, 132, 60))
        d.ellipse((18, 22, 86, 86), fill=(110, 255, 175, 70))

        # 3D bottom & right depth extrusion
        d.polygon([(22, 34), (74, 24), (84, 34), (84, 78), (32, 88), (22, 78)], fill=(120, 132, 148, 255), outline=outline)
        d.polygon([(74, 24), (84, 34), (84, 78), (74, 68)], fill=(96, 108, 124, 255), outline=outline)
        # Front metallic ivory face
        d.rounded_rectangle((18, 30, 74, 80), radius=10, fill=(242, 246, 252, 255), outline=outline, width=4)
        # Top carry handle
        d.rounded_rectangle((36, 18, 56, 32), radius=5, fill=(78, 90, 108, 255), outline=outline, width=3)
        d.rectangle((41, 22, 51, 28), fill=(18, 24, 34, 255))
        # Gloss specular rim
        d.line([(24, 35), (68, 35)], fill=(255, 255, 255, 230), width=3)

        # 3D Red Cross with subtle shadow
        d.rectangle((42, 43, 52, 70), fill=(162, 24, 34, 255))
        d.rectangle((33, 52, 61, 61), fill=(162, 24, 34, 255))
        d.rectangle((41, 41, 51, 68), fill=(238, 48, 58, 255))
        d.rectangle((32, 50, 60, 59), fill=(238, 48, 58, 255))
        d.line([(42, 42), (50, 42)], fill=(255, 168, 172, 220), width=2)

        return _pil_to_surface(img.resize((52, 52), Image.Resampling.LANCZOS))

    def _build_jetpack_boost_3d(self) -> pygame.Surface:
        # 2x supersampled 3D Twin-Thruster Unlimited Jetpack Boost Core (108x108 -> 54x54)
        W, H = 108, 108
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        outline = (16, 18, 24, 255)

        # Cyan-gold aura halo
        d.ellipse((8, 10, 100, 98), fill=(48, 206, 255, 58))
        d.ellipse((18, 18, 90, 90), fill=(255, 198, 58, 72))

        # Mini rocket exhaust flames under twin nozzles
        d.polygon([(26, 78), (42, 78), (34, 98)], fill=(255, 152, 36, 235))
        d.polygon([(30, 78), (38, 78), (34, 90)], fill=(190, 248, 255, 245))
        d.polygon([(66, 78), (82, 78), (74, 98)], fill=(255, 152, 36, 235))
        d.polygon([(70, 78), (78, 78), (74, 90)], fill=(190, 248, 255, 245))

        # Twin 3D metallic cylinders (left & right)
        for cx in (34, 74):
            d.rounded_rectangle((cx - 14, 22, cx + 14, 76), radius=10, fill=(214, 156, 36, 255), outline=outline, width=4)
            # Cylinder highlight & shadow side
            d.rounded_rectangle((cx - 10, 26, cx - 2, 72), radius=5, fill=(255, 218, 112, 230))
            d.rounded_rectangle((cx + 4, 26, cx + 10, 72), radius=4, fill=(144, 96, 22, 220))
            # Nozzle flare
            d.polygon([(cx - 10, 74), (cx + 10, 74), (cx + 13, 83), (cx - 13, 83)], fill=(66, 74, 88, 255), outline=outline)

        # Center bridge & glowing cyan infinity reactor core
        d.rounded_rectangle((42, 34, 66, 64), radius=6, fill=(44, 54, 72, 255), outline=outline, width=3)
        d.ellipse((46, 40, 62, 58), fill=(52, 226, 255, 255), outline=(220, 252, 255, 255), width=2)
        # Lightning spark
        d.polygon([(55, 38), (49, 49), (54, 49), (52, 60), (59, 47), (54, 47)], fill=(255, 252, 200, 255))

        return _pil_to_surface(img.resize((54, 54), Image.Resampling.LANCZOS))

    def _build_weapon_3d(self, weapon_key: str) -> pygame.Surface:
        # 2x supersampled 3D metallic floating firearm sprite (128x76 -> 64x38)
        W, H = 128, 76
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        spec = WEAPONS.get(weapon_key, WEAPONS["m4"])
        glow_col = spec["color"]

        # Soft tinted holographic ring behind weapon
        d.ellipse((14, 10, 114, 66), fill=(*glow_col, 48))

        gun = Image.new("RGBA", (112, 56), (0, 0, 0, 0))
        gd = ImageDraw.Draw(gun)
        outline = (14, 16, 22, 255)
        dark = (42, 48, 58, 255)
        mid = (96, 104, 118, 255)
        hi = (168, 178, 194, 255)

        if weapon_key == "pistol":
            # Compact tactical M9
            gd.rounded_rectangle((30, 16, 78, 28), radius=3, fill=mid, outline=outline, width=3)
            gd.line([(34, 19), (74, 19)], fill=hi, width=2)
            gd.polygon([(30, 27), (44, 27), (39, 46), (25, 46)], fill=dark, outline=outline)
            gd.rectangle((56, 12, 60, 16), fill=hi)
        elif weapon_key == "deagle":
            # Heavy Chrome/Gold Desert Eagle with long sculpted slide
            gd.rounded_rectangle((22, 13, 92, 27), radius=3, fill=(214, 188, 112, 255), outline=outline, width=3)
            gd.line([(26, 16), (88, 16)], fill=(255, 242, 188, 240), width=3)
            gd.polygon([(24, 26), (40, 26), (34, 48), (18, 48)], fill=dark, outline=outline)
            gd.rectangle((86, 16, 94, 23), fill=hi, outline=outline, width=2)
        elif weapon_key == "shotgun":
            # SPAS-12 combat shotgun (folding heat shield + pump + stock)
            gd.polygon([(8, 22), (30, 19), (30, 32), (10, 38)], fill=dark, outline=outline)
            gd.rounded_rectangle((28, 16, 74, 29), radius=4, fill=mid, outline=outline, width=3)
            gd.line([(32, 19), (70, 19)], fill=hi, width=2)
            gd.rectangle((72, 17, 106, 23), fill=hi, outline=outline, width=2)
            gd.rectangle((56, 25, 92, 32), fill=(138, 84, 46, 255), outline=outline, width=2)
            gd.polygon([(30, 28), (42, 28), (37, 42), (26, 42)], fill=dark, outline=outline)
        elif weapon_key == "sniper":
            # AWP Sniper with olive chassis, fluted barrel, bipod & scope
            gd.polygon([(6, 21), (32, 19), (32, 31), (8, 37)], fill=(58, 84, 54, 255), outline=outline)
            gd.rounded_rectangle((30, 17, 72, 29), radius=3, fill=(82, 114, 74, 255), outline=outline, width=3)
            gd.rectangle((70, 19, 110, 24), fill=hi, outline=outline, width=2)
            gd.rounded_rectangle((38, 7, 68, 16), radius=3, fill=dark, outline=outline, width=2)
            gd.line([(42, 10), (64, 10)], fill=(140, 236, 255, 220), width=2)
            gd.rectangle((46, 29, 58, 42), fill=dark, outline=outline)
        elif weapon_key == "smg":
            # MP5/UZI compact SMG
            gd.rounded_rectangle((16, 19, 32, 29), radius=3, fill=dark, outline=outline, width=2)
            gd.rounded_rectangle((28, 15, 76, 30), radius=4, fill=mid, outline=outline, width=3)
            gd.line([(32, 18), (72, 18)], fill=hi, width=2)
            gd.polygon([(52, 29), (62, 29), (57, 48), (47, 48)], fill=dark, outline=outline)
            gd.rectangle((76, 19, 94, 25), fill=hi, outline=outline, width=2)
        elif weapon_key == "m4":
            # M4A1 tactical carbine (collapsible stock, quad-rail handguard, carry/optic, curved mag)
            gd.polygon([(6, 21), (28, 19), (28, 30), (8, 35)], fill=dark, outline=outline)
            gd.rounded_rectangle((26, 16, 70, 29), radius=3, fill=(76, 86, 102, 255), outline=outline, width=3)
            gd.rounded_rectangle((64, 17, 90, 27), radius=2, fill=mid, outline=outline, width=2)
            gd.line([(32, 19), (86, 19)], fill=hi, width=2)
            gd.rectangle((90, 20, 106, 24), fill=hi, outline=outline, width=2)
            gd.rounded_rectangle((38, 9, 58, 16), radius=2, fill=dark, outline=outline, width=2)
            gd.polygon([(48, 28), (58, 28), (62, 46), (52, 46)], fill=dark, outline=outline)
        else:
            # AK-47 Rifle
            gd.polygon([(8, 22), (30, 19), (30, 31), (10, 37)], fill=(138, 82, 42, 255), outline=outline)
            gd.rounded_rectangle((28, 16, 72, 29), radius=3, fill=mid, outline=outline, width=3)
            gd.rectangle((70, 18, 92, 27), fill=(150, 92, 48, 255), outline=outline, width=2)
            gd.rectangle((92, 20, 106, 24), fill=hi, outline=outline, width=2)
            gd.polygon([(50, 28), (60, 28), (66, 46), (55, 46)], fill=(168, 108, 48, 255), outline=outline)

        # Tilt weapon slightly upward (-14 deg) for iconic 3D floating pickup silhouette
        tilted = gun.rotate(14, resample=Image.Resampling.BICUBIC, expand=True)
        shadow = tilted.copy()
        shadow.paste((8, 10, 14, 140), mask=tilted.split()[3])
        gx = (W - tilted.width) // 2
        gy = (H - tilted.height) // 2
        img.alpha_composite(shadow, (gx + 3, gy + 4))
        img.alpha_composite(tilted, (gx, gy))

        return _pil_to_surface(img.resize((64, 38), Image.Resampling.LANCZOS))

    def draw_pickups(
        self,
        surface: pygame.Surface,
        pickups: List[PickupNode],
        cam_x: float,
        cam_y: float,
        time_sec: float,
        font: pygame.font.Font,
    ) -> None:
        view_w, view_h = surface.get_size()
        for pk in pickups:
            px = int(pk.x - cam_x)
            base_y = int(pk.y - cam_y)
            if px < -64 or px > view_w + 64 or base_y < -64 or base_y > view_h + 64:
                continue

            # Perspective 3D circular holo pedestal
            pad_col = (52, 66, 90)
            ring_col = COLOR_DANGER if pk.kind == "health" else ((64, 224, 255) if pk.kind == "jetpack_boost" else COLOR_ACCENT)
            pygame.draw.ellipse(surface, (16, 22, 32), (px - 22, base_y + 10, 44, 12))
            pygame.draw.ellipse(surface, pad_col, (px - 20, base_y + 8, 40, 10))
            if pk.active:
                pulse = 0.65 + 0.35 * math.sin(time_sec * 4.5 + pk.id)
                pygame.draw.ellipse(surface, ring_col, (px - 20, base_y + 8, 40, 10), width=2)
                bob_y = int(base_y - 4 + math.sin(time_sec * 3.4 + pk.id) * 5.0)
                # Subtle soft vertical holo beam
                beam_h = 26
                beam = pygame.Surface((32, beam_h), pygame.SRCALPHA)
                pygame.draw.rect(beam, (*ring_col, int(38 * pulse)), (2, 0, 28, beam_h), border_radius=8)
                surface.blit(beam, (px - 16, bob_y - 8))

                sprite = self.get_sprite(pk.kind, pk.value)
                surface.blit(sprite, sprite.get_rect(center=(px, bob_y - 4)))

                if pk.kind == "health":
                    tag = "+HP"
                    tcol = (120, 255, 165)
                elif pk.kind == "jetpack_boost":
                    tag = "JET 1m"
                    tcol = (110, 238, 255)
                else:
                    tag = _weapon_badge(pk.value)
                    tcol = WEAPONS.get(pk.value, WEAPONS["m4"])["color"]

                lbl = font.render(tag, True, tcol)
                bg_w = lbl.get_width() + 10
                pill = pygame.Surface((bg_w, lbl.get_height() + 4), pygame.SRCALPHA)
                pygame.draw.rect(pill, (12, 16, 24, 185), (0, 0, bg_w, pill.get_height()), border_radius=6)
                surface.blit(pill, (px - bg_w // 2, bob_y + 17))
                surface.blit(lbl, lbl.get_rect(center=(px, bob_y + 19 + lbl.get_height() // 2)))
            else:
                # Recharging progress arc on pad
                ratio = max(0.0, 1.0 - (pk.cooldown / max(0.1, pk.respawn_time)))
                pygame.draw.rect(surface, (42, 52, 70), (px - 14, base_y + 11, int(28 * ratio), 4), border_radius=2)


_POWERUP_3D_INSTANCE: Optional[Powerup3DRenderer] = None


def get_powerup_3d_renderer() -> Powerup3DRenderer:
    global _POWERUP_3D_INSTANCE
    if _POWERUP_3D_INSTANCE is None:
        _POWERUP_3D_INSTANCE = Powerup3DRenderer()
    return _POWERUP_3D_INSTANCE


def reset_powerup_3d_renderer() -> None:
    global _POWERUP_3D_INSTANCE
    _POWERUP_3D_INSTANCE = None
