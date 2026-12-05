"""Interactive Mini Militia 'Doodle Army' Avatar Studio + Custom Photo Upload."""

from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pygame
from PIL import Image

from customization.avatar_builder import (
    BEARD_STYLES,
    BOOT_COLORS,
    DRESS_STYLES,
    EYEWEAR_STYLES,
    GEAR_STYLES,
    GLOVE_COLORS,
    HAIR_COLORS,
    HAIR_STYLES,
    HEAD_TONES,
    MUSTACHE_STYLES,
    AvatarStyle,
    draw_mini_militia_head_pil,
    render_mini_militia_head_png,
)
from customization.face_crop import (
    crop_face_to_avatar,
    detect_face_center,
    pil_to_pygame_surface,
)
from customization.face_upload import (
    delete_face_file,
    load_image_for_editor,
    open_image_file_dialog,
)
from database.models import Database, PlayerProfile
from game.character_3d import get_character_3d_rig
from game.player import Player
from game.porattam_theme import HexCombatButton, get_theme_assets
from game.renderer import FaceSurfaceCache
from settings import (
    CHARACTERS_DIR,
    COLOR_ACCENT,
    COLOR_TEXT,
    COLOR_TEXT_DIM,
    JETPACK_PALETTE,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)


class _TileSpec:
    """Represents one option tile inside the 3x5 right-hand Mini Militia grid."""

    def __init__(self, kind: str, index: int, label: str, selected: bool = False) -> None:
        self.kind = kind
        self.index = index
        self.label = label
        self.selected = selected


class CharacterEditorScreen:
    """Exact Mini Militia Avatar Studio: 5 left icon tabs, live soldier stage, 3x5 gray grid, BACK & SAVE."""

    def __init__(self, profile: PlayerProfile, db: Database, face_cache: FaceSurfaceCache) -> None:
        self.profile = profile
        self.db = db
        self.face_cache = face_cache

        self.style = AvatarStyle.load(profile.username)
        self.raw_image: Optional[Image.Image] = None
        self.crop_cx = 0.5
        self.crop_cy = 0.5
        self.crop_zoom = 1.2
        self.preview_pil: Optional[Image.Image] = None
        self.preview_surf: Optional[pygame.Surface] = None
        self.custom_photo_active = False
        self.status_msg = ""
        self.done = False
        self.theme = get_theme_assets()

        # Default to Tab 4 (Body/Gear: Boots | Gloves | Chest Gear) just like Mini Militia Avatar screen
        self.active_tab = 4
        self._tab_rects: List[pygame.Rect] = [
            pygame.Rect(40, 26 + i * 136, 122, 114) for i in range(5)
        ]
        # 3 columns x 5 rows of #a2a5ab gray tiles on the right
        self._grid_rects: List[pygame.Rect] = []
        cols, rows = 3, 5
        tile_w, tile_h = 116, 102
        gap_x, gap_y = 26, 18
        gx0, gy0 = 766, 22
        for r in range(rows):
            for c in range(cols):
                self._grid_rects.append(
                    pygame.Rect(gx0 + c * (tile_w + gap_x), gy0 + r * (tile_h + gap_y), tile_w, tile_h)
                )

        # Compact bottom-stage Outfit cycle controls so Tuxedo / Camo / Recon can also be swapped directly
        self._outfit_prev_rect = pygame.Rect(278, 594, 40, 36)
        self._outfit_next_rect = pygame.Rect(558, 594, 40, 36)

        self.back_btn = HexCombatButton((748, 638, 222, 74), "BACK", self._on_back, scheme="green", shape="tab_bottom")
        self.save_btn = HexCombatButton((996, 638, 222, 74), "SAVE", self._on_save, scheme="green", shape="tab_bottom")

        self.preview_player = Player(
            player_id="preview",
            name=profile.username,
            x=0,
            y=0,
            suit_color=DRESS_STYLES[self.style.dress_idx][1],
            jetpack_color=profile.jetpack_color if isinstance(profile.jetpack_color, tuple) and len(profile.jetpack_color) == 3 and isinstance(profile.jetpack_color[0], int) else JETPACK_PALETTE[0][1],
            face_path=profile.face_path,
        )
        self.preview_player.jetpack.is_thrusting = False
        self._head_preview_surf: Optional[pygame.Surface] = None

        self._load_existing_face()
        self._sync_live_head()

    def _load_existing_face(self) -> None:
        if self.profile.face_path and Path(self.profile.face_path).exists():
            fname = Path(self.profile.face_path).name
            is_generated = (
                fname.endswith("_mm_head.png")
                or fname in ("noobie_head.png", "porattam_avatar_3d.png", "default_3d_face.png")
            )
            try:
                with Image.open(self.profile.face_path) as img:
                    self.preview_pil = img.convert("RGBA")
                    self.preview_surf = pil_to_pygame_surface(
                        self.preview_pil.resize((128, 128), Image.Resampling.LANCZOS)
                    )
                    self.custom_photo_active = not is_generated
                return
            except Exception:
                pass
        self.preview_pil = None
        self.preview_surf = None
        self.custom_photo_active = False

    def _sync_live_head(self) -> None:
        self.preview_player.suit_color = DRESS_STYLES[self.style.dress_idx][1]
        if self.custom_photo_active and self.preview_surf is not None:
            self._head_preview_surf = self.preview_surf
            self.preview_player.face_path = self.profile.face_path
            return
        pil_head = draw_mini_militia_head_pil(self.style, size=256)
        self._head_preview_surf = pil_to_pygame_surface(pil_head.resize((40, 40), Image.Resampling.LANCZOS))
        self.preview_player.face_path = "_mm_head.png"

    def _on_head_style_changed(self) -> None:
        self.custom_photo_active = False
        self._sync_live_head()

    def _on_preset(self) -> None:
        self.style = AvatarStyle()
        self.raw_image = None
        self.custom_photo_active = False
        self.preview_player.jetpack_color = JETPACK_PALETTE[0][1]
        self._sync_live_head()
        self.status_msg = "Reset to classic Noobie look."

    def _on_upload(self) -> None:
        selected = open_image_file_dialog()
        if not selected:
            return
        try:
            self.raw_image = load_image_for_editor(selected)
            self.crop_cx, self.crop_cy = detect_face_center(self.raw_image)
            self.crop_zoom = 1.2
            self.preview_pil = crop_face_to_avatar(self.raw_image, self.crop_cx, self.crop_cy, self.crop_zoom)
            self.preview_surf = pil_to_pygame_surface(
                self.preview_pil.resize((128, 128), Image.Resampling.LANCZOS)
            )
            self.custom_photo_active = True
            self._sync_live_head()
            self.status_msg = "Custom face photo loaded. Click SAVE to apply."
        except Exception as exc:
            self.status_msg = f"Image load failed: {exc}"

    def _on_remove_face(self) -> None:
        self.raw_image = None
        self.custom_photo_active = False
        self.preview_pil = None
        self.preview_surf = None
        self._sync_live_head()
        self.status_msg = "Custom photo removed."

    def _on_save(self) -> None:
        safe = "".join(c for c in self.profile.username if c.isalnum() or c in ("_", "-")) or "player"
        self.style.save(self.profile.username)

        out_path: Optional[str] = None
        if self.custom_photo_active and self.preview_pil is not None:
            CHARACTERS_DIR.mkdir(parents=True, exist_ok=True)
            target = CHARACTERS_DIR / f"{safe}_avatar.png"
            self.preview_pil.save(target, format="PNG")
            out_path = str(target)
        else:
            delete_face_file(self.profile.face_path)
            target = render_mini_militia_head_png(self.style, self.profile.username)
            out_path = str(target)

        self.profile.face_path = out_path
        self.profile.suit_color = DRESS_STYLES[self.style.dress_idx][1]
        self.profile.jetpack_color = self.preview_player.jetpack_color

        # Clear cached torso/boot/glove style for this user
        rig = get_character_3d_rig()
        rig._style_cache.pop(self.profile.username, None)

        self.db.save_character(self.profile)
        self.face_cache.invalidate(self.profile.face_path)
        self.done = True

    def _on_back(self) -> None:
        self.done = True

    def _get_grid_specs(self) -> List[_TileSpec]:
        """Build the 15 visible tile definitions (3 cols x 5 rows) for the active left tab."""
        specs: List[Optional[_TileSpec]] = [None] * 15

        def put(col: int, row: int, spec: _TileSpec) -> None:
            if 0 <= col < 3 and 0 <= row < 5:
                specs[row * 3 + col] = spec

        if self.active_tab == 0:
            # Hairstyles | Hair Colors | Jetpack Colors
            for r in range(min(5, len(HAIR_STYLES))):
                put(0, r, _TileSpec("hair", r, HAIR_STYLES[r], self.style.hair_idx == r))
            for r in range(min(5, len(HAIR_COLORS))):
                put(1, r, _TileSpec("hair_col", r, HAIR_COLORS[r][0], self.style.hair_color_idx == r))
            jp_colors = [c for _, c in JETPACK_PALETTE]
            jp_idx = jp_colors.index(self.preview_player.jetpack_color) if self.preview_player.jetpack_color in jp_colors else 0
            for r in range(min(5, len(JETPACK_PALETTE))):
                put(2, r, _TileSpec("jetpack", r, JETPACK_PALETTE[r][0], jp_idx == r))

        elif self.active_tab == 1:
            # Beards | Mustaches | Skin Tones
            for r in range(min(5, len(BEARD_STYLES))):
                put(0, r, _TileSpec("beard", r, BEARD_STYLES[r], self.style.beard_idx == r))
            for r in range(min(5, len(MUSTACHE_STYLES))):
                put(1, r, _TileSpec("mustache", r, MUSTACHE_STYLES[r], self.style.mustache_idx == r))
            for r in range(min(5, len(HEAD_TONES))):
                put(2, r, _TileSpec("tone", r, HEAD_TONES[r][0], self.style.head_idx == r))

        elif self.active_tab == 2:
            # Skin Tones | Dress Uniforms | Photo & Preset Actions
            for r in range(min(5, len(HEAD_TONES))):
                put(0, r, _TileSpec("tone", r, HEAD_TONES[r][0], self.style.head_idx == r))
            for r in range(min(5, len(DRESS_STYLES))):
                put(1, r, _TileSpec("dress", r, DRESS_STYLES[r][0], self.style.dress_idx == r))
            put(2, 0, _TileSpec("action_upload", 0, "Photo", self.custom_photo_active))
            put(2, 1, _TileSpec("action_remove", 0, "Clear", not self.custom_photo_active))
            put(2, 2, _TileSpec("action_preset", 0, "Reset", False))
            put(2, 3, _TileSpec("dress", 5 if len(DRESS_STYLES) > 5 else 0, DRESS_STYLES[5][0] if len(DRESS_STYLES) > 5 else "", self.style.dress_idx == 5))
            put(2, 4, _TileSpec("dress", 6 if len(DRESS_STYLES) > 6 else 1, DRESS_STYLES[6][0] if len(DRESS_STYLES) > 6 else "", self.style.dress_idx == 6))

        elif self.active_tab == 3:
            # Eyewear / Glasses | Hats / Hair | Hair Colors (extra 6-7 + Neon Green)
            for r in range(min(5, len(EYEWEAR_STYLES))):
                put(0, r, _TileSpec("eyewear", r, EYEWEAR_STYLES[r], self.style.eyewear_idx == r))
            hat_choices = [0, 5, 4, 1, 3]  # Helmet, Beret, Bandana, Spiky, Mohawk
            for r, hidx in enumerate(hat_choices):
                put(1, r, _TileSpec("hair", hidx, HAIR_STYLES[hidx], self.style.hair_idx == hidx))
            col_choices = [2, 1, 0, 5, 6]  # Neon Green, Jet Black, Brown, Electric Blue, Silver
            for r, cidx in enumerate(col_choices):
                if cidx < len(HAIR_COLORS):
                    put(2, r, _TileSpec("hair_col", cidx, HAIR_COLORS[cidx][0], self.style.hair_color_idx == cidx))

        else:
            # Tab 4 (Default open view matching Reference Image 2):
            # Col 0: Boots | Col 1: Gloves | Col 2: Chest Gear (None, Bandolier, Straps, Vest, Armor)
            for r in range(min(5, len(BOOT_COLORS))):
                put(0, r, _TileSpec("boot", r, BOOT_COLORS[r][0], self.style.boot_color_idx == r))
            for r in range(min(5, len(GLOVE_COLORS))):
                put(1, r, _TileSpec("glove", r, GLOVE_COLORS[r][0], self.style.glove_color_idx == r))
            for r in range(min(5, len(GEAR_STYLES))):
                put(2, r, _TileSpec("gear", r, GEAR_STYLES[r], self.style.gear_idx == r))

        return [s if s is not None else _TileSpec("empty", 0, "", False) for s in specs]

    def _apply_tile(self, spec: _TileSpec) -> None:
        if spec.kind == "hair":
            self.style.hair_idx = spec.index
            self._on_head_style_changed()
        elif spec.kind == "hair_col":
            self.style.hair_color_idx = spec.index
            self._on_head_style_changed()
        elif spec.kind == "beard":
            self.style.beard_idx = spec.index
            self._on_head_style_changed()
        elif spec.kind == "mustache":
            self.style.mustache_idx = spec.index
            self._on_head_style_changed()
        elif spec.kind == "tone":
            self.style.head_idx = spec.index
            self._on_head_style_changed()
        elif spec.kind == "eyewear":
            self.style.eyewear_idx = spec.index
            self._on_head_style_changed()
        elif spec.kind == "dress":
            self.style.dress_idx = spec.index % len(DRESS_STYLES)
            self._sync_live_head()
        elif spec.kind == "boot":
            self.style.boot_color_idx = spec.index % len(BOOT_COLORS)
        elif spec.kind == "glove":
            self.style.glove_color_idx = spec.index % len(GLOVE_COLORS)
        elif spec.kind == "gear":
            self.style.gear_idx = spec.index % len(GEAR_STYLES)
        elif spec.kind == "jetpack":
            self.preview_player.jetpack_color = JETPACK_PALETTE[spec.index % len(JETPACK_PALETTE)][1]
        elif spec.kind == "action_upload":
            self._on_upload()
        elif spec.kind == "action_remove":
            self._on_remove_face()
        elif spec.kind == "action_preset":
            self._on_preset()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._on_back()
                return

        if self.back_btn.handle_event(event) or self.save_btn.handle_event(event):
            return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            for idx, rect in enumerate(self._tab_rects):
                if rect.collidepoint(pos):
                    self.active_tab = idx
                    return

            if self._outfit_prev_rect.collidepoint(pos):
                self.style.dress_idx = (self.style.dress_idx - 1) % len(DRESS_STYLES)
                self._sync_live_head()
                return
            if self._outfit_next_rect.collidepoint(pos):
                self.style.dress_idx = (self.style.dress_idx + 1) % len(DRESS_STYLES)
                self._sync_live_head()
                return

            specs = self._get_grid_specs()
            for idx, rect in enumerate(self._grid_rects):
                if rect.collidepoint(pos) and idx < len(specs):
                    self._apply_tile(specs[idx])
                    return

    def _draw_left_tab_icon(self, surface: pygame.Surface, tab_idx: int, rect: pygame.Rect) -> None:
        """Draw crisp vector icons inside the 5 left gray category tiles matching Mini Militia."""
        cx, cy = rect.center
        white = (246, 248, 250)
        dark = (14, 16, 20)

        if tab_idx == 0:
            # Dome head with hair wave on top
            pygame.draw.ellipse(surface, white, (cx - 28, cy - 26, 56, 52))
            pygame.draw.ellipse(surface, dark, (cx - 28, cy - 26, 56, 52), width=3)
            pygame.draw.polygon(
                surface,
                dark,
                [(cx - 26, cy - 12), (cx - 18, cy - 30), (cx - 4, cy - 24), (cx + 12, cy - 32), (cx + 26, cy - 14), (cx + 10, cy - 16), (cx - 8, cy - 14)],
            )
        elif tab_idx == 1:
            # Head with thick chevron mustache
            pygame.draw.ellipse(surface, white, (cx - 28, cy - 26, 56, 52))
            pygame.draw.ellipse(surface, dark, (cx - 28, cy - 26, 56, 52), width=3)
            pygame.draw.polygon(
                surface,
                dark,
                [(cx - 20, cy + 12), (cx - 8, cy + 2), (cx + 8, cy + 2), (cx + 20, cy + 12), (cx + 12, cy + 16), (cx, cy + 11), (cx - 12, cy + 16)],
            )
        elif tab_idx == 2:
            # Mask / Face head with chin detail
            pygame.draw.rect(surface, white, (cx - 26, cy - 26, 52, 52), border_radius=18)
            pygame.draw.rect(surface, dark, (cx - 26, cy - 26, 52, 52), width=3, border_radius=18)
            pygame.draw.line(surface, (110, 114, 122), (cx - 12, cy - 10), (cx - 4, cy - 8), 2)
            pygame.draw.line(surface, (110, 114, 122), (cx + 12, cy - 10), (cx + 4, cy - 8), 2)
            pygame.draw.arc(surface, dark, (cx - 22, cy + 4, 44, 20), 3.2, 6.2, 5)
        elif tab_idx == 3:
            # Head with black cap & round glasses
            pygame.draw.ellipse(surface, white, (cx - 26, cy - 22, 52, 48))
            pygame.draw.ellipse(surface, dark, (cx - 26, cy - 22, 52, 48), width=3)
            pygame.draw.arc(surface, dark, (cx - 28, cy - 30, 56, 36), 0.0, 3.14, 14)
            pygame.draw.line(surface, dark, (cx - 16, cy - 10), (cx + 34, cy - 6), 5)
            pygame.draw.circle(surface, dark, (cx - 10, cy + 4), 10, width=3)
            pygame.draw.circle(surface, dark, (cx + 12, cy + 4), 10, width=3)
            pygame.draw.line(surface, dark, (cx, cy + 4), (cx + 2, cy + 4), 3)
        else:
            # Soldier torso & head gear silhouette
            pygame.draw.circle(surface, white, (cx, cy - 16), 14)
            pygame.draw.circle(surface, (120, 124, 130), (cx, cy - 16), 14, width=2)
            pygame.draw.polygon(
                surface,
                white,
                [(cx - 22, cy + 4), (cx + 22, cy + 4), (cx + 18, cy + 32), (cx - 18, cy + 32)],
            )
            pygame.draw.polygon(
                surface,
                dark,
                [(cx - 22, cy + 4), (cx + 22, cy + 4), (cx + 18, cy + 32), (cx - 18, cy + 32)],
                width=2,
            )

    def _draw_tile_icon(self, surface: pygame.Surface, spec: _TileSpec, rect: pygame.Rect, font: pygame.font.Font) -> None:
        cx, cy = rect.center
        outline = (16, 18, 22)

        if spec.kind == "boot":
            col = BOOT_COLORS[spec.index][1]
            pts = [(cx - 28, cy - 8), (cx + 4, cy - 8), (cx + 28, cy + 2), (cx + 28, cy + 12), (cx - 28, cy + 12)]
            pygame.draw.polygon(surface, col, pts)
            pygame.draw.polygon(surface, outline, pts, width=2)
            pygame.draw.rect(surface, (140, 144, 152), (cx - 28, cy + 11, 56, 5))
            pygame.draw.rect(surface, outline, (cx - 28, cy + 11, 56, 5), width=2)
        elif spec.kind == "glove":
            if spec.index == 0:
                return
            col = GLOVE_COLORS[spec.index][1]
            pygame.draw.rect(surface, col, (cx - 12, cy - 11, 24, 22), border_radius=6)
            pygame.draw.rect(surface, outline, (cx - 12, cy - 11, 24, 22), width=2, border_radius=6)
            pygame.draw.circle(surface, col, (cx + 10, cy - 3), 5)
            pygame.draw.circle(surface, outline, (cx + 10, cy - 3), 5, width=2)
        elif spec.kind == "gear":
            gname = GEAR_STYLES[spec.index]
            if gname == "None":
                lbl = font.render("NONE", True, (68, 72, 82))
                surface.blit(lbl, lbl.get_rect(center=(cx, cy)))
            elif gname == "Ammo Bandolier":
                pygame.draw.line(surface, (48, 52, 58), (cx - 28, cy - 28), (cx + 28, cy + 28), 10)
                for k in range(-3, 4):
                    bx, by = cx + k * 8, cy + k * 8
                    pygame.draw.line(surface, (164, 168, 178), (bx - 4, by + 4), (bx + 4, by - 4), 4)
                    pygame.draw.line(surface, outline, (bx - 5, by + 5), (bx + 5, by - 5), 1)
            elif gname == "Combat Straps":
                pygame.draw.line(surface, (36, 38, 44), (cx - 18, cy - 26), (cx - 14, cy + 18), 5)
                pygame.draw.line(surface, (36, 38, 44), (cx + 18, cy - 26), (cx + 14, cy + 18), 5)
                pygame.draw.line(surface, (36, 38, 44), (cx - 32, cy + 18), (cx + 32, cy + 10), 6)
            elif gname == "Tactical Vest":
                pygame.draw.polygon(surface, (52, 56, 62), [(cx - 22, cy - 22), (cx - 12, cy - 22), (cx - 10, cy - 4), (cx + 10, cy - 4), (cx + 12, cy - 22), (cx + 22, cy - 22), (cx + 26, cy + 26), (cx - 26, cy + 26)])
                pygame.draw.polygon(surface, outline, [(cx - 22, cy - 22), (cx - 12, cy - 22), (cx - 10, cy - 4), (cx + 10, cy - 4), (cx + 12, cy - 22), (cx + 22, cy - 22), (cx + 26, cy + 26), (cx - 26, cy + 26)], width=2)
                for px in (-18, -4, 10):
                    pygame.draw.rect(surface, (38, 42, 48), (cx + px, cy + 2, 10, 22))
                    pygame.draw.rect(surface, outline, (cx + px, cy + 2, 10, 22), width=2)
            else:
                pygame.draw.polygon(surface, (76, 84, 98), [(cx - 24, cy - 22), (cx + 24, cy - 22), (cx + 26, cy + 14), (cx, cy + 28), (cx - 26, cy + 14)])
                pygame.draw.polygon(surface, outline, [(cx - 24, cy - 22), (cx + 24, cy - 22), (cx + 26, cy + 14), (cx, cy + 28), (cx - 26, cy + 14)], width=2)
        elif spec.kind in ("hair_col", "tone", "jetpack"):
            if spec.kind == "hair_col":
                col = HAIR_COLORS[spec.index][1]
            elif spec.kind == "tone":
                col = HEAD_TONES[spec.index][1]
            else:
                col = JETPACK_PALETTE[spec.index % len(JETPACK_PALETTE)][1]
            pygame.draw.circle(surface, col, (cx, cy - 6), 24)
            pygame.draw.circle(surface, outline, (cx, cy - 6), 24, width=2)
            lbl = font.render(spec.label[:10], True, outline)
            surface.blit(lbl, lbl.get_rect(center=(cx, cy + 30)))
        elif spec.kind == "dress":
            jacket = DRESS_STYLES[spec.index][1]
            pygame.draw.polygon(surface, jacket, [(cx - 20, cy - 18), (cx + 20, cy - 18), (cx + 24, cy + 14), (cx - 24, cy + 14)])
            if jacket == (28, 30, 36):
                pygame.draw.polygon(surface, (242, 244, 248), [(cx - 8, cy - 18), (cx + 8, cy - 18), (cx, cy + 2)])
            pygame.draw.polygon(surface, outline, [(cx - 20, cy - 18), (cx + 20, cy - 18), (cx + 24, cy + 14), (cx - 24, cy + 14)], width=2)
            lbl = font.render(spec.label.split()[0], True, outline)
            surface.blit(lbl, lbl.get_rect(center=(cx, cy + 30)))
        elif spec.kind == "eyewear":
            ename = EYEWEAR_STYLES[spec.index]
            if ename == "None":
                lbl = font.render("NONE", True, (68, 72, 82))
                surface.blit(lbl, lbl.get_rect(center=(cx, cy)))
            else:
                pygame.draw.rect(surface, (24, 26, 30), (cx - 28, cy - 10, 24, 16), border_radius=4)
                pygame.draw.rect(surface, (24, 26, 30), (cx + 4, cy - 10, 24, 16), border_radius=4)
                pygame.draw.line(surface, (24, 26, 30), (cx - 4, cy - 4), (cx + 4, cy - 4), 3)
                if ename == "Cyber Visor":
                    pygame.draw.rect(surface, (44, 224, 246), (cx - 26, cy - 8, 52, 12), border_radius=3)
                lbl = font.render(ename.split()[0], True, outline)
                surface.blit(lbl, lbl.get_rect(center=(cx, cy + 24)))
        elif spec.label:
            short = spec.label[:11]
            lbl = font.render(short, True, outline)
            surface.blit(lbl, lbl.get_rect(center=(cx, cy)))

    def draw(
        self,
        surface: pygame.Surface,
        fonts: Dict[str, pygame.font.Font],
        time_sec: float,
    ) -> None:
        surface.blit(self.theme.avatar_bg, (0, 0))
        small = fonts["small"]
        med = fonts.get("med", small)

        # 1. Left column: 5 vertical rounded light-gray category tabs
        for idx, rect in enumerate(self._tab_rects):
            active = idx == self.active_tab
            bg = (196, 200, 206) if active else (164, 166, 172)
            border = COLOR_ACCENT if active else (18, 20, 24)
            pygame.draw.rect(surface, bg, rect, border_radius=12)
            pygame.draw.rect(surface, border, rect, width=3 if active else 2, border_radius=12)
            self._draw_left_tab_icon(surface, idx, rect)

        # 2. Live Mini Militia Soldier Preview on stage (no floating bar)
        stage_cx, stage_cy = 438, 370
        rig = get_character_3d_rig()
        mini_stage = pygame.Surface((96, 112), pygame.SRCALPHA)
        self.preview_player.box.x = 34
        self.preview_player.box.y = 26
        self.preview_player.aim_angle = -0.1
        self.preview_player.facing = 1
        rig.draw(
            mini_stage,
            self.preview_player,
            0.0,
            0.0,
            self._head_preview_surf,
            small,
            is_local=True,
            time_sec=time_sec,
            show_hud_bar=False,
            style_override=self.style,
        )
        big_soldier = pygame.transform.smoothscale(mini_stage, (96 * 3, 112 * 3))
        surface.blit(big_soldier, big_soldier.get_rect(center=(stage_cx, stage_cy)))

        # Subtle compact Outfit quick-switcher strip right under feet
        dress_name = DRESS_STYLES[self.style.dress_idx][0]
        for btn_r, arrow in ((self._outfit_prev_rect, "<"), (self._outfit_next_rect, ">")):
            pygame.draw.rect(surface, (48, 122, 46), btn_r, border_radius=6)
            pygame.draw.rect(surface, (138, 226, 126), btn_r, width=2, border_radius=6)
            atxt = med.render(arrow, True, COLOR_TEXT)
            surface.blit(atxt, atxt.get_rect(center=btn_r.center))
        otxt = small.render(f"Outfit: {dress_name}", True, COLOR_TEXT)
        surface.blit(otxt, otxt.get_rect(center=(438, 612)))

        if self.status_msg:
            st = small.render(self.status_msg, True, COLOR_TEXT_DIM)
            surface.blit(st, st.get_rect(center=(438, 650)))

        # 3. Right side: 3x5 light-gray rounded vector tiles
        specs = self._get_grid_specs()
        for idx, rect in enumerate(self._grid_rects):
            spec = specs[idx]
            hovered = rect.collidepoint(pygame.mouse.get_pos()) and spec.kind != "empty"
            bg = (188, 192, 198) if (spec.selected or hovered) else (162, 165, 171)
            pygame.draw.rect(surface, bg, rect, border_radius=12)
            border = (246, 130, 28) if spec.selected else ((238, 242, 248) if hovered else (20, 22, 26))
            pygame.draw.rect(surface, border, rect, width=3 if spec.selected else 2, border_radius=12)
            if spec.kind != "empty":
                self._draw_tile_icon(surface, spec, rect, small)

        # 4. Bottom-right angled steel-blue BACK & SAVE buttons
        big_btn_font = fonts.get("big", med)
        self.back_btn.draw(surface, big_btn_font)
        self.save_btn.draw(surface, big_btn_font)
