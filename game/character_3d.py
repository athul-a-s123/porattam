"""Classic Mini Militia 'Noobie'-style articulated character rig (moving head, hands, legs, dress, weapons)."""

import math
import random
from pathlib import Path
from typing import Dict, Optional, Tuple

import pygame
from PIL import Image, ImageDraw

from customization.avatar_builder import (
    BEARD_STYLES,
    BOOT_COLORS,
    DRESS_STYLES,
    GEAR_STYLES,
    GLOVE_COLORS,
    HAIR_STYLES,
    AvatarStyle,
    draw_mini_militia_head_pil,
)
from game.player import Player
from settings import COLOR_DANGER, COLOR_PRIMARY, COLOR_SUCCESS, COLOR_TEXT, COLOR_WARNING, IMAGES_DIR


def _pil_to_surface(img: Image.Image) -> pygame.Surface:
    rgba = img.convert("RGBA")
    return pygame.image.fromstring(rgba.tobytes(), rgba.size, "RGBA").convert_alpha()


def _shade(rgb: Tuple[int, int, int], f: float) -> Tuple[int, int, int, int]:
    return (
        max(0, min(255, int(rgb[0] * f))),
        max(0, min(255, int(rgb[1] * f))),
        max(0, min(255, int(rgb[2] * f))),
        255,
    )


def _match_dress(suit_rgb: Tuple[int, int, int]) -> Tuple[Tuple[int, int, int], Tuple[int, int, int], bool]:
    for _, jacket, pants, camo in DRESS_STYLES:
        if suit_rgb == jacket:
            return jacket, pants, camo
    # Fallback for custom/legacy suit_color palettes
    pants = (
        max(20, int(suit_rgb[0] * 0.82)),
        max(20, int(suit_rgb[1] * 0.82)),
        max(20, int(suit_rgb[2] * 0.82)),
    )
    return suit_rgb, pants, True


class Character3DRig:
    """Renders classic Mini Militia 'Noobie'-style articulated soldiers with bold black outlines."""

    def __init__(self) -> None:
        self._torso_cache: Dict[Tuple[Tuple[int, int, int], int], pygame.Surface] = {}
        self._jetpack_cache: Dict[Tuple[int, int, int], pygame.Surface] = {}
        self._leg_cache: Dict[Tuple[Tuple[int, int, int], bool, int], pygame.Surface] = {}
        self._arm_cache: Dict[Tuple[Tuple[int, int, int], bool, int], pygame.Surface] = {}
        self._weapon_cache: Dict[str, pygame.Surface] = {}
        self._bot_head_cache: Dict[Tuple[int, int, int], pygame.Surface] = {}
        self._style_cache: Dict[str, AvatarStyle] = {}
        self._noobie_head: Optional[pygame.Surface] = self._load_noobie_head()

    def _load_noobie_head(self) -> Optional[pygame.Surface]:
        p = IMAGES_DIR / "noobie_head.png"
        if p.exists():
            with Image.open(p) as raw:
                return _pil_to_surface(raw.convert("RGBA").resize((40, 40), Image.Resampling.LANCZOS))
        img = draw_mini_militia_head_pil(AvatarStyle(), size=256).resize((40, 40), Image.Resampling.LANCZOS)
        return _pil_to_surface(img)

    def _get_torso(self, suit_rgb: Tuple[int, int, int], gear_idx: int = 0) -> pygame.Surface:
        key = (suit_rgb, int(gear_idx) % len(GEAR_STYLES))
        if key in self._torso_cache:
            return self._torso_cache[key]

        jacket, _, _ = _match_dress(suit_rgb)
        gear_name = GEAR_STYLES[key[1]]
        is_tuxedo = jacket == (28, 30, 36)
        # 2x supersampled (68x64 -> 34x32) buttoned collared military shirt or tuxedo
        W, H = 68, 64
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        outline = (18, 18, 22, 255)

        # Boxy-tapered jacket body
        poly = [(12, 8), (56, 8), (62, 58), (6, 58)]
        draw.polygon(poly, fill=(*jacket, 255), outline=outline)
        draw.line([(12, 8), (56, 8), (62, 58), (6, 58), (12, 8)], fill=outline, width=4)

        if is_tuxedo:
            # Crisp white V-shirt front + bowtie matching Mini Militia tuxedo
            draw.polygon([(23, 8), (45, 8), (34, 38)], fill=(242, 244, 248, 255), outline=outline)
            draw.polygon([(20, 8), (34, 38), (24, 36), (15, 13)], fill=(44, 48, 56, 255), outline=outline)
            draw.polygon([(48, 8), (34, 38), (44, 36), (53, 13)], fill=(44, 48, 56, 255), outline=outline)
            # Bowtie
            draw.polygon([(26, 9), (34, 13), (26, 17)], fill=(18, 20, 24, 255), outline=outline)
            draw.polygon([(42, 9), (34, 13), (42, 17)], fill=(18, 20, 24, 255), outline=outline)
            draw.ellipse((32, 11, 36, 15), fill=(36, 38, 44, 255))
            # Center seam + tuxedo buttons
            draw.line([(34, 38), (34, 57)], fill=outline, width=3)
            for by in (43, 51):
                draw.ellipse((36, by - 2, 41, by + 3), fill=(180, 184, 194, 255), outline=outline, width=1)
        else:
            # Shirt collar lapels
            collar_col = _shade(jacket, 1.12)
            draw.polygon([(20, 6), (34, 16), (26, 20), (16, 12)], fill=collar_col, outline=outline)
            draw.polygon([(48, 6), (34, 16), (42, 20), (52, 12)], fill=collar_col, outline=outline)

            # Center button placket & 3 buttons
            draw.line([(34, 16), (34, 57)], fill=outline, width=3)
            for by in (28, 39, 50):
                draw.ellipse((37, by - 2, 42, by + 3), fill=(38, 42, 34, 255), outline=outline, width=1)

            # Two buttoned chest pockets
            pock_col = _shade(jacket, 0.90)
            for px in (14, 43):
                draw.rectangle((px, 24, px + 13, 38), fill=pock_col, outline=outline, width=2)
                draw.line([(px, 29), (px + 13, 29)], fill=outline, width=2)

        # Chest Gear overlay (Ammo Bandolier / Combat Straps / Tactical Vest / Heavy Armor)
        if gear_name == "Ammo Bandolier":
            draw.line([(12, 11), (56, 54)], fill=(48, 50, 56, 255), width=11)
            draw.line([(12, 11), (56, 54)], fill=outline, width=2)
            for t in range(7):
                u = 0.14 + t * 0.12
                bx = int(12 + u * 44)
                by = int(11 + u * 43)
                draw.rectangle((bx - 3, by - 5, bx + 2, by + 3), fill=(168, 174, 184, 255), outline=outline, width=1)
                draw.rectangle((bx - 2, by - 6, bx + 1, by - 3), fill=(214, 168, 72, 255))
        elif gear_name == "Combat Straps":
            strap = (44, 48, 54, 255)
            draw.rectangle((18, 8, 25, 56), fill=strap, outline=outline, width=2)
            draw.rectangle((43, 8, 50, 56), fill=strap, outline=outline, width=2)
            draw.rectangle((9, 38, 59, 46), fill=strap, outline=outline, width=2)
            draw.rectangle((29, 37, 39, 47), fill=(138, 146, 158, 255), outline=outline, width=2)
        elif gear_name == "Tactical Vest":
            vest_col = (54, 58, 66, 255)
            draw.polygon([(14, 12), (24, 12), (27, 26), (41, 26), (44, 12), (54, 12), (58, 55), (10, 55)], fill=vest_col, outline=outline)
            for px in (13, 27, 41):
                draw.rectangle((px, 34, px + 11, 51), fill=(42, 46, 52, 255), outline=outline, width=2)
                draw.line([(px, 39), (px + 11, 39)], fill=outline, width=2)
        elif gear_name == "Heavy Armor":
            armor_col = (84, 92, 106, 255)
            draw.polygon([(11, 10), (57, 10), (59, 46), (34, 56), (9, 46)], fill=armor_col, outline=outline)
            draw.line([(18, 22), (50, 22)], fill=outline, width=3)
            draw.polygon([(20, 26), (48, 26), (44, 44), (34, 50), (24, 44)], fill=(66, 74, 88, 255), outline=outline)

        surf = _pil_to_surface(img.resize((34, 32), Image.Resampling.LANCZOS))
        self._torso_cache[key] = surf
        return surf

    def _get_jetpack(self, jp_rgb: Tuple[int, int, int]) -> pygame.Surface:
        if jp_rgb in self._jetpack_cache:
            return self._jetpack_cache[jp_rgb]

        # 2x supersampled cartoon-outlined Mini Militia twin-tank jetpack (36x54 -> 18x27)
        W, H = 36, 54
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        outline = (18, 18, 22, 255)
        draw.rounded_rectangle((8, 6, 28, 42), radius=8, fill=(*jp_rgb, 255), outline=outline, width=3)
        draw.rectangle((10, 18, 26, 24), fill=_shade(jp_rgb, 0.70), outline=outline, width=2)
        draw.polygon([(12, 42), (24, 42), (28, 51), (8, 51)], fill=(96, 102, 112, 255), outline=outline)

        surf = _pil_to_surface(img.resize((18, 27), Image.Resampling.LANCZOS))
        self._jetpack_cache[jp_rgb] = surf
        return surf

    def _get_leg(self, suit_rgb: Tuple[int, int, int], is_rear: bool, boot_color_idx: int = 0) -> pygame.Surface:
        bidx = int(boot_color_idx) % len(BOOT_COLORS)
        key = (suit_rgb, is_rear, bidx)
        if key in self._leg_cache:
            return self._leg_cache[key]

        _, pants_rgb, use_camo = _match_dress(suit_rgb)
        factor = 0.78 if is_rear else 1.0
        base_p = tuple(max(0, min(255, int(c * factor))) for c in pants_rgb)

        # 2x supersampled (34x44 -> 17x22): Camo trousers + wide flat-bottomed Noobie combat boot
        W, H = 34, 44
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        outline = (18, 18, 22, 255)

        draw.rectangle((7, 2, 24, 27), fill=(*base_p, 255), outline=outline, width=3)
        if use_camo:
            camo_dark = _shade(base_p, 0.48)
            camo_tan = _shade(base_p, 1.25)
            for bx, by, bw, bh, ccol in [
                (9, 5, 8, 7, camo_dark),
                (15, 13, 7, 8, camo_dark),
                (9, 17, 7, 6, camo_tan),
                (14, 4, 7, 6, camo_tan),
            ]:
                draw.ellipse((bx, by, bx + bw, by + bh), fill=ccol)
            draw.rectangle((7, 2, 24, 27), outline=outline, width=3)

        # Chunky Mini Militia flat-tread combat boot pointing right
        boot_rgb = BOOT_COLORS[bidx][1]
        boot_col = _shade(boot_rgb, 0.78 if is_rear else 1.0)
        sole_col = _shade(boot_rgb, 0.55) if boot_rgb[0] > 200 else (140, 142, 148, 255)
        draw.polygon([(5, 25), (22, 25), (31, 31), (31, 38), (5, 38)], fill=boot_col, outline=outline)
        draw.line([(5, 25), (22, 25), (31, 31), (31, 38), (5, 38), (5, 25)], fill=outline, width=3)
        draw.rectangle((5, 37, 30, 42), fill=sole_col, outline=outline, width=2)

        surf = _pil_to_surface(img.resize((17, 22), Image.Resampling.LANCZOS))
        self._leg_cache[key] = surf
        return surf

    def _get_arm(self, suit_rgb: Tuple[int, int, int], is_rear: bool, glove_color_idx: int = 0) -> pygame.Surface:
        gidx = int(glove_color_idx) % len(GLOVE_COLORS)
        key = (suit_rgb, is_rear, gidx)
        if key in self._arm_cache:
            return self._arm_cache[key]

        jacket, _, _ = _match_dress(suit_rgb)
        factor = 0.78 if is_rear else 1.0
        col = tuple(max(0, min(255, int(c * factor))) for c in jacket)

        # Horizontal arm extending right from shoulder (40x20 -> 20x10)
        W, H = 40, 20
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        outline = (18, 18, 22, 255)

        draw.rounded_rectangle((2, 3, 27, 17), radius=5, fill=(*col, 255), outline=outline, width=3)
        if jacket == (28, 30, 36):
            # White tuxedo shirt cuff peek
            draw.rectangle((22, 4, 27, 16), fill=(238, 240, 244, 255), outline=outline, width=2)
        glove_rgb = GLOVE_COLORS[gidx][1]
        glove_col = _shade(glove_rgb, 0.78 if is_rear else 1.0)
        draw.ellipse((24, 3, 38, 17), fill=glove_col, outline=outline, width=3)

        surf = _pil_to_surface(img.resize((20, 10), Image.Resampling.LANCZOS))
        self._arm_cache[key] = surf
        return surf

    def _get_weapon(self, weapon_key: str) -> pygame.Surface:
        if weapon_key in self._weapon_cache:
            return self._weapon_cache[weapon_key]

        W, H = 88, 36
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        outline = (16, 18, 22, 255)
        steel_dark = (48, 52, 60, 255)
        steel_mid = (92, 98, 110, 255)
        steel_hi = (146, 154, 168, 255)

        if weapon_key == "pistol":
            draw.rounded_rectangle((20, 10, 48, 18), radius=3, fill=steel_mid, outline=outline, width=3)
            draw.polygon([(20, 17), (28, 17), (25, 30), (17, 30)], fill=steel_dark, outline=outline)
        elif weapon_key == "deagle":
            draw.rounded_rectangle((18, 9, 54, 18), radius=3, fill=(214, 188, 112, 255), outline=outline, width=3)
            draw.polygon([(18, 17), (27, 17), (23, 31), (15, 31)], fill=steel_dark, outline=outline)
        elif weapon_key == "m4":
            draw.polygon([(6, 14), (24, 12), (24, 21), (8, 25)], fill=steel_dark, outline=outline)
            draw.rounded_rectangle((22, 10, 56, 20), radius=3, fill=(76, 86, 102, 255), outline=outline, width=3)
            draw.rectangle((56, 13, 76, 17), fill=steel_hi, outline=outline, width=2)
            draw.rounded_rectangle((32, 5, 48, 10), radius=2, fill=steel_dark, outline=outline)
            draw.polygon([(38, 19), (46, 19), (49, 31), (41, 31)], fill=steel_dark, outline=outline)
        elif weapon_key == "shotgun":
            draw.polygon([(6, 15), (24, 13), (24, 23), (8, 26)], fill=(116, 72, 42, 255), outline=outline)
            draw.rounded_rectangle((22, 11, 56, 20), radius=3, fill=steel_mid, outline=outline, width=3)
            draw.rectangle((48, 12, 78, 16), fill=steel_hi, outline=outline, width=2)
            draw.rectangle((42, 17, 68, 21), fill=(124, 78, 46, 255), outline=outline, width=2)
        elif weapon_key == "sniper":
            draw.polygon([(4, 14), (24, 12), (24, 22), (6, 26)], fill=(62, 82, 58, 255), outline=outline)
            draw.rounded_rectangle((22, 11, 56, 20), radius=3, fill=(76, 98, 72, 255), outline=outline, width=3)
            draw.rectangle((54, 12, 86, 16), fill=steel_hi, outline=outline, width=2)
            draw.rounded_rectangle((28, 4, 52, 11), radius=3, fill=steel_dark, outline=outline, width=2)
            draw.rectangle((34, 19, 44, 29), fill=steel_dark, outline=outline)
        elif weapon_key == "smg":
            draw.rounded_rectangle((12, 12, 24, 19), radius=2, fill=steel_dark, outline=outline)
            draw.rounded_rectangle((22, 10, 56, 21), radius=4, fill=steel_mid, outline=outline, width=3)
            draw.polygon([(40, 20), (47, 20), (44, 33), (37, 33)], fill=steel_dark, outline=outline)
            draw.rectangle((56, 13, 68, 17), fill=steel_hi, outline=outline)
        else:
            draw.polygon([(4, 14), (24, 12), (24, 22), (6, 25)], fill=steel_dark, outline=outline)
            draw.rounded_rectangle((22, 10, 56, 20), radius=3, fill=steel_mid, outline=outline, width=3)
            draw.polygon([(38, 19), (46, 19), (49, 32), (41, 32)], fill=steel_dark, outline=outline)
            draw.rectangle((56, 13, 82, 17), fill=steel_hi, outline=outline, width=2)
            draw.rectangle((30, 5, 48, 10), fill=steel_dark, outline=outline)

        surf = _pil_to_surface(img.resize((44, 18), Image.Resampling.LANCZOS))
        self._weapon_cache[weapon_key] = surf
        return surf

    def _get_bot_head(self, suit_rgb: Tuple[int, int, int]) -> pygame.Surface:
        if suit_rgb in self._bot_head_cache:
            return self._bot_head_cache[suit_rgb]

        # Classic Mini Militia style bot heads with distinct hair/beard/helmet variants
        seed = (suit_rgb[0] + suit_rgb[1] * 3 + suit_rgb[2] * 5)
        dress_idx = next((i for i, (_, j, _, _) in enumerate(DRESS_STYLES) if j == suit_rgb), seed % len(DRESS_STYLES))
        style = AvatarStyle(
            head_idx=seed % 4,
            hair_idx=seed % len(HAIR_STYLES),
            mustache_idx=(seed // 2) % 4,
            beard_idx=(seed // 3) % len(BEARD_STYLES),
            hair_color_idx=(seed // 5) % 4,
            dress_idx=dress_idx,
        )
        img = draw_mini_militia_head_pil(style, size=160).resize((40, 40), Image.Resampling.LANCZOS)
        surf = _pil_to_surface(img)
        self._bot_head_cache[suit_rgb] = surf
        return surf

    def _resolve_head_surface(self, player: Player, face_surface: Optional[pygame.Surface]) -> pygame.Surface:
        is_default = bool(
            player.face_path and Path(player.face_path).name in ("default_3d_face.png", "porattam_avatar_3d.png", "noobie_head.png")
        )
        if (is_default or (not player.is_bot and face_surface is None)) and self._noobie_head is not None:
            return self._noobie_head
        if face_surface is not None:
            if player.face_path and player.face_path.endswith("_mm_head.png"):
                return pygame.transform.smoothscale(face_surface, (40, 40))
            sz = 34
            framed = pygame.Surface((sz, sz), pygame.SRCALPHA)
            scaled = pygame.transform.smoothscale(face_surface, (30, 30))
            framed.blit(scaled, (2, 2))
            pygame.draw.circle(framed, (18, 18, 22), (sz // 2, sz // 2), 16, width=2)
            return framed
        return self._get_bot_head(player.suit_color)

    def _get_player_style(self, player: Player) -> Optional[AvatarStyle]:
        if player.is_bot:
            return None
        cached = self._style_cache.get(player.name)
        if cached is None:
            cached = AvatarStyle.load(player.name)
            self._style_cache[player.name] = cached
        return cached

    def draw(
        self,
        surface: pygame.Surface,
        player: Player,
        cam_x: float,
        cam_y: float,
        face_surface: Optional[pygame.Surface],
        font: pygame.font.Font,
        is_local: bool = False,
        time_sec: float = 0.0,
        show_hud_bar: bool = True,
        style_override: Optional[AvatarStyle] = None,
    ) -> None:
        if not player.alive:
            return

        style = style_override if style_override is not None else self._get_player_style(player)
        boot_idx = style.boot_color_idx if style is not None else 0
        glove_idx = style.glove_color_idx if style is not None else 0
        gear_idx = style.gear_idx if style is not None else 0

        cx = int(player.box.centerx - cam_x)
        top_y = int(player.box.y - cam_y)

        lean_deg = max(-8.0, min(8.0, -player.vx * 0.025))
        body_bob = abs(math.sin(player.walk_phase)) * 2.0 if (player.on_ground and abs(player.vx) > 20.0) else 0.0

        facing = player.facing
        local_pitch = math.sin(player.aim_angle) * 24.0
        head_rot_deg = -local_pitch if facing > 0 else local_pitch

        # 1. Mini Militia Jetpack & Flame
        jp_surf = self._get_jetpack(player.jetpack_color)
        if facing < 0:
            jp_surf = pygame.transform.flip(jp_surf, True, False)
        jp_rot = pygame.transform.rotozoom(jp_surf, lean_deg, 1.0)
        jp_cx = cx - facing * 13
        jp_cy = int(top_y + 30 - body_bob)

        if player.jetpack.is_thrusting:
            flame_len = 14 + int(abs(math.sin(time_sec * 36.0)) * 12)
            nozzle_y = jp_cy + 13
            outer_col = (54, 218, 255) if player.unlimited_jetpack_timer > 0.0 else (255, 130, 32)
            inner_col = (225, 252, 255) if player.unlimited_jetpack_timer > 0.0 else (255, 242, 150)
            pygame.draw.polygon(
                surface,
                outer_col,
                [(jp_cx - 5, nozzle_y), (jp_cx + 5, nozzle_y), (jp_cx, nozzle_y + flame_len)],
            )
            pygame.draw.polygon(
                surface,
                inner_col,
                [(jp_cx - 3, nozzle_y), (jp_cx + 3, nozzle_y), (jp_cx, nozzle_y + int(flame_len * 0.58))],
            )
        surface.blit(jp_rot, jp_rot.get_rect(center=(jp_cx, jp_cy)))

        # 2. Moving Camo Trousers & Chunky Combat Boots
        hip_x = cx
        hip_y = int(top_y + 40 - body_bob)
        if not player.on_ground:
            rear_leg_deg = (-22.0 if facing > 0 else 22.0) + lean_deg * 0.8
            front_leg_deg = (16.0 if facing > 0 else -16.0) + lean_deg * 0.8
        elif abs(player.vx) > 20.0:
            stride = math.sin(player.walk_phase) * 34.0
            rear_leg_deg = -stride
            front_leg_deg = stride
        else:
            rear_leg_deg = -8.0 * facing
            front_leg_deg = 10.0 * facing

        for is_rear, leg_deg, x_off in ((True, rear_leg_deg, -3 * facing), (False, front_leg_deg, 4 * facing)):
            leg_s = self._get_leg(player.suit_color, is_rear=is_rear, boot_color_idx=boot_idx)
            if facing < 0:
                leg_s = pygame.transform.flip(leg_s, True, False)
            rot_leg = pygame.transform.rotozoom(leg_s, leg_deg, 1.0)
            rad = math.radians(-leg_deg)
            offset_y = math.cos(rad) * 8.0
            offset_x = math.sin(rad) * 8.0
            surface.blit(rot_leg, rot_leg.get_rect(center=(int(hip_x + x_off + offset_x), int(hip_y + offset_y))))

        # 3. Collared Button-Up Dress Jacket / Tuxedo Torso + Chest Gear
        torso_s = self._get_torso(player.suit_color, gear_idx=gear_idx)
        if facing < 0:
            torso_s = pygame.transform.flip(torso_s, True, False)
        if player.hit_flash_timer > 0.0:
            torso_s = torso_s.copy()
            torso_s.fill((255, 110, 110, 255), special_flags=pygame.BLEND_RGBA_MULT)
        rot_torso = pygame.transform.rotozoom(torso_s, lean_deg, 1.0)
        torso_cy = int(top_y + 30 - body_bob)
        surface.blit(rot_torso, rot_torso.get_rect(center=(cx, torso_cy)))

        # 4. Rear Supporting Arm + Glove
        shoulder_x = cx - facing * 2
        shoulder_y = int(top_y + 29 - body_bob)
        gun_recoil = 4.0 if player.muzzle_flash_timer > 0.0 else 0.0
        reload_dip = (0.48 * facing) if player.current_weapon.reloading else 0.0
        eff_angle = player.aim_angle + reload_dip
        cos_a = math.cos(eff_angle)
        sin_a = math.sin(eff_angle)

        rear_arm = self._get_arm(player.suit_color, is_rear=True, glove_color_idx=glove_idx)
        rear_rot = pygame.transform.rotozoom(rear_arm, -math.degrees(eff_angle), 1.0)
        rx = shoulder_x + cos_a * (8.0 - gun_recoil * 0.5)
        ry = shoulder_y + sin_a * (8.0 - gun_recoil * 0.5)
        surface.blit(rear_rot, rear_rot.get_rect(center=(int(rx), int(ry))))

        # 5. Moving Mini Militia Head (Hair, Beard, Mustache, Helmet)
        head_s = self._resolve_head_surface(player, face_surface)
        if facing < 0:
            head_s = pygame.transform.flip(head_s, True, False)
        rot_head = pygame.transform.rotozoom(head_s, head_rot_deg + lean_deg * 0.4, 1.0)
        head_y = int(top_y + 9 - body_bob)
        if player.invuln_timer > 0.0 and int(time_sec * 12) % 2 == 0:
            rot_head = rot_head.copy()
            rot_head.set_alpha(180)
        surface.blit(rot_head, rot_head.get_rect(center=(cx, head_y)))

        # 6. Weapon & Front Trigger Arm + Glove
        weap_s = self._get_weapon(player.current_weapon.key)
        if facing < 0:
            weap_s = pygame.transform.flip(weap_s, False, True)
        rot_weap = pygame.transform.rotozoom(weap_s, -math.degrees(eff_angle), 1.0)
        weap_dist = 13.0 - gun_recoil
        wx = shoulder_x + cos_a * weap_dist
        wy = shoulder_y + sin_a * weap_dist
        surface.blit(rot_weap, rot_weap.get_rect(center=(int(wx), int(wy))))

        front_arm = self._get_arm(player.suit_color, is_rear=False, glove_color_idx=glove_idx)
        if facing < 0:
            front_arm = pygame.transform.flip(front_arm, False, True)
        front_rot = pygame.transform.rotozoom(front_arm, -math.degrees(eff_angle), 1.0)
        fx = shoulder_x + cos_a * (6.0 - gun_recoil) - facing * 2
        fy = shoulder_y + sin_a * (6.0 - gun_recoil) + 1
        surface.blit(front_rot, front_rot.get_rect(center=(int(fx), int(fy))))

        if player.muzzle_flash_timer > 0.0:
            barrel_len = player.current_weapon.spec["length"] + 7
            mx = int(shoulder_x + cos_a * barrel_len)
            my = int(shoulder_y + sin_a * barrel_len)
            pygame.draw.circle(surface, (255, 244, 158), (mx, my), 7)
            pygame.draw.circle(surface, (255, 148, 36), (mx, my), 4)

        # Mini Militia close-quarters Melee Blade + Slash Arc
        if player.melee_timer > 0.0:
            swing_progress = 1.0 - (player.melee_timer / 0.22)
            swing_angle = player.aim_angle + (-0.9 + swing_progress * 1.8) * facing
            scos = math.cos(swing_angle)
            ssin = math.sin(swing_angle)
            kx1, ky1 = int(shoulder_x + scos * 14), int(shoulder_y + ssin * 14)
            kx2, ky2 = int(shoulder_x + scos * 38), int(shoulder_y + ssin * 38)
            pygame.draw.line(surface, (220, 234, 248), (kx1, ky1), (kx2, ky2), 4)
            pygame.draw.line(surface, (42, 48, 56), (kx1, ky1), (int(shoulder_x + scos * 20), int(shoulder_y + ssin * 20)), 5)
            arc_r = 44
            arc_rect = pygame.Rect(shoulder_x - arc_r, shoulder_y - arc_r, arc_r * 2, arc_r * 2)
            start_a = -player.aim_angle - 0.85
            end_a = -player.aim_angle + 0.85
            pygame.draw.arc(surface, (255, 248, 190), arc_rect, start_a, end_a, 4)
            pygame.draw.arc(surface, (140, 232, 255), arc_rect.inflate(-6, -6), start_a, end_a, 2)

        if not show_hud_bar:
            return

        # 7. Nametag & HP Bar
        bar_w = 42
        bar_x = cx - bar_w // 2
        bar_y = top_y - 20
        pygame.draw.rect(surface, (16, 20, 28), (bar_x - 1, bar_y - 1, bar_w + 2, 6), border_radius=3)
        hp_ratio = max(0.0, player.hp / max(1, player.max_hp))
        hp_col = COLOR_SUCCESS if hp_ratio > 0.5 else (COLOR_WARNING if hp_ratio > 0.25 else COLOR_DANGER)
        pygame.draw.rect(surface, hp_col, (bar_x, bar_y, int(bar_w * hp_ratio), 4), border_radius=2)

        name_col = COLOR_PRIMARY if is_local else COLOR_TEXT
        ntxt = font.render(player.name, True, name_col)
        surface.blit(ntxt, ntxt.get_rect(midbottom=(cx, bar_y - 2)))


_RIG_INSTANCE: Optional[Character3DRig] = None


def get_character_3d_rig() -> Character3DRig:
    global _RIG_INSTANCE
    if _RIG_INSTANCE is None:
        _RIG_INSTANCE = Character3DRig()
    return _RIG_INSTANCE


def reset_character_3d_rig() -> None:
    global _RIG_INSTANCE
    _RIG_INSTANCE = None
