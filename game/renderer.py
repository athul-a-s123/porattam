"""2D rendering for arenas, characters with custom faces, weapons, effects, and HUD."""

import base64
import io
import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pygame
from PIL import Image

from customization.face_crop import pil_to_pygame_surface
from game.bullet import Bullet, Grenade, Particle
from game.collision import segment_intersects_rect
from game.map import GameMap, PickupNode
from game.player import Player
from game.powerups_3d import get_powerup_3d_renderer
from settings import (
    COLOR_ACCENT,
    COLOR_DANGER,
    COLOR_PANEL,
    COLOR_PRIMARY,
    COLOR_SUCCESS,
    COLOR_TEXT,
    COLOR_TEXT_DIM,
    COLOR_WARNING,
    MELEE_COOLDOWN,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    WEAPONS,
)

SCOPE_BTN_CENTER = (818, 54)
MELEE_BTN_CENTER = (892, 54)
GRENADE_BTN_CENTER = (966, 54)
HUD_ACTION_RADIUS = 30


class FaceSurfaceCache:
    """Loads, scales, and caches custom face PNGs (from disk or base64) as Pygame surfaces."""

    def __init__(self) -> None:
        self._cache: Dict[str, pygame.Surface] = {}

    def invalidate(self, key: str) -> None:
        self._cache.pop(key, None)

    def clear(self) -> None:
        self._cache.clear()

    def get_from_path(self, path: Optional[str], size: int = 28) -> Optional[pygame.Surface]:
        if not path:
            return None
        cache_key = f"path:{path}:{size}"
        if cache_key in self._cache:
            return self._cache[cache_key]
        p = Path(path)
        if not p.exists():
            return None
        try:
            with Image.open(p) as img:
                resized = img.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
                surf = pil_to_pygame_surface(resized)
                self._cache[cache_key] = surf
                return surf
        except Exception:
            return None

    def get_from_b64(self, player_id: str, b64_data: Optional[str], size: int = 28) -> Optional[pygame.Surface]:
        if not b64_data:
            return None
        cache_key = f"b64:{player_id}:{len(b64_data)}:{size}"
        if cache_key in self._cache:
            return self._cache[cache_key]
        try:
            raw = base64.b64decode(b64_data)
            with Image.open(io.BytesIO(raw)) as img:
                resized = img.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
                surf = pil_to_pygame_surface(resized)
                self._cache[cache_key] = surf
                return surf
        except Exception:
            return None


def draw_map_background(
    surface: pygame.Surface,
    game_map: GameMap,
    cam_x: float,
    cam_y: float,
    time_sec: float = 0.0,
) -> None:
    """Draw vertical sky gradient, distant parallax hills/towers, and platforms."""
    if game_map.key == "tharavaadu":
        from game.tharavaadu_art import get_tharavaadu_renderer

        get_tharavaadu_renderer().draw_environment(surface, game_map, cam_x, cam_y, time_sec)
        return

    w, h = surface.get_size()
    top = game_map.bg_top
    bot = game_map.bg_bottom
    # Fast banded gradient
    bands = 24
    band_h = h // bands + 1
    for i in range(bands):
        t = i / max(1, bands - 1)
        col = (
            int(top[0] + (bot[0] - top[0]) * t),
            int(top[1] + (bot[1] - top[1]) * t),
            int(top[2] + (bot[2] - top[2]) * t),
        )
        pygame.draw.rect(surface, col, (0, i * band_h, w, band_h))

    # Subtle parallax skyline silhouettes
    silhouette_col = (
        max(0, top[0] - 8),
        max(0, top[1] - 8),
        max(0, top[2] - 8),
    )
    parallax_x = -(cam_x * 0.25) % 320
    base_y = h - 40
    for idx in range(-1, w // 320 + 3):
        bx = int(parallax_x + idx * 320)
        pillar_h = 110 + ((idx * 73) % 140)
        pygame.draw.rect(surface, silhouette_col, (bx + 20, base_y - pillar_h, 120, pillar_h + 60))
        pygame.draw.rect(surface, silhouette_col, (bx + 170, base_y - (pillar_h // 2 + 50), 90, pillar_h // 2 + 90))

    # Solid platforms
    for plat in game_map.platforms:
        rx = int(plat.x - cam_x)
        ry = int(plat.y - cam_y)
        rw = int(plat.w)
        rh = int(plat.h)
        if rx + rw < -40 or rx > w + 40 or ry + rh < -40 or ry > h + 40:
            continue
        rect = pygame.Rect(rx, ry, rw, rh)
        pygame.draw.rect(surface, game_map.platform_fill, rect, border_radius=4)
        # Top trim highlight
        trim_h = min(6, max(2, rh // 4))
        pygame.draw.rect(surface, game_map.platform_edge, (rx, ry, rw, trim_h), border_radius=3)
        pygame.draw.rect(surface, (20, 24, 30), rect, width=2, border_radius=4)


def draw_pickups(
    surface: pygame.Surface,
    pickups: List[PickupNode],
    cam_x: float,
    cam_y: float,
    time_sec: float,
    font: pygame.font.Font,
) -> None:
    """Draw 3D-shaded floating Mini Militia powerups (health, 1-min unlimited jetpack, weapons)."""
    get_powerup_3d_renderer().draw_pickups(surface, pickups, cam_x, cam_y, time_sec, font)


def draw_player_character(
    surface: pygame.Surface,
    player: Player,
    cam_x: float,
    cam_y: float,
    face_surface: Optional[pygame.Surface],
    font: pygame.font.Font,
    is_local: bool = False,
    time_sec: float = 0.0,
    show_hud_bar: bool = True,
) -> None:
    """Render articulated Mini Militia style soldier (moving head, arms, legs, jetpack, weapons)."""
    from game.character_3d import get_character_3d_rig

    get_character_3d_rig().draw(
        surface,
        player,
        cam_x,
        cam_y,
        face_surface,
        font,
        is_local=is_local,
        time_sec=time_sec,
        show_hud_bar=show_hud_bar,
    )


def draw_bullets_and_effects(
    surface: pygame.Surface,
    bullets: List[Bullet],
    grenades: List[Grenade],
    particles: List[Particle],
    cam_x: float,
    cam_y: float,
) -> None:
    """Render bullet tracers, bouncing grenades, and particles."""
    view_w, view_h = surface.get_size()
    for b in bullets:
        bx = b.x - cam_x
        by = b.y - cam_y
        if bx < -30 or bx > view_w + 30 or by < -30 or by > view_h + 30:
            continue
        spd = max(1.0, math.hypot(b.vx, b.vy))
        tx = bx - (b.vx / spd) * 14.0
        ty = by - (b.vy / spd) * 14.0
        pygame.draw.line(surface, b.color, (int(tx), int(ty)), (int(bx), int(by)), 3)
        pygame.draw.circle(surface, (255, 255, 255), (int(bx), int(by)), 2)

    for g in grenades:
        gx = int(g.x - cam_x)
        gy = int(g.y - cam_y)
        pygame.draw.circle(surface, (76, 128, 68), (gx, gy), 7)
        pygame.draw.circle(surface, COLOR_WARNING, (gx, gy - 5), 3)

    for p in particles:
        px = int(p.x - cam_x)
        py = int(p.y - cam_y)
        ratio = max(0.2, p.life / max(0.01, p.max_life))
        pygame.draw.circle(surface, p.color, (px, py), max(1, int(p.size * ratio)))


def draw_scope_laser(
    surface: pygame.Surface,
    player: Player,
    game_map: GameMap,
    cam_x: float,
    cam_y: float,
) -> None:
    """Draw Mini Militia tactical laser / rangefinder line from barrel when scoped."""
    if not player.alive:
        return
    spec = player.current_weapon.spec
    px, py = player.gun_pivot
    barrel_len = spec["length"] + 6
    start_w = (px + math.cos(player.aim_angle) * barrel_len, py + math.sin(player.aim_angle) * barrel_len)
    max_dist = min(float(spec["range"]), 1400.0 if player.current_weapon.key == "sniper" else 950.0)
    end_w = (
        start_w[0] + math.cos(player.aim_angle) * max_dist,
        start_w[1] + math.sin(player.aim_angle) * max_dist,
    )
    best_dist = max_dist
    best_pt = end_w
    for plat in game_map.platforms:
        hit = segment_intersects_rect(start_w, end_w, plat)
        if hit is not None:
            d = math.hypot(hit[0] - start_w[0], hit[1] - start_w[1])
            if d < best_dist:
                best_dist = d
                best_pt = hit

    sx1, sy1 = int(start_w[0] - cam_x), int(start_w[1] - cam_y)
    sx2, sy2 = int(best_pt[0] - cam_x), int(best_pt[1] - cam_y)
    laser_col = (255, 68, 74) if player.current_weapon.key == "sniper" else spec["color"]
    pygame.draw.line(surface, laser_col, (sx1, sy1), (sx2, sy2), 2 if player.current_weapon.key == "sniper" else 1)
    pygame.draw.circle(surface, laser_col, (sx2, sy2), 4 if player.current_weapon.key == "sniper" else 3)


def draw_scope_overlay(
    surface: pygame.Surface,
    local_player: Player,
    fonts: Dict[str, pygame.font.Font],
    scope_key_label: str = "Z",
) -> None:
    """Draw Mini Militia optical scope frame & magnification banner when scoped in."""
    spec = local_player.current_weapon.spec
    zoom_lbl = spec.get("scope_label", "1.5x")
    accent = spec["color"]

    # Subtle dark optical rim vignette around screen corners
    vig = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    pygame.draw.rect(vig, (8, 12, 18, 95), (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), width=18)
    pygame.draw.rect(vig, (*accent, 145), (18, 18, SCREEN_WIDTH - 36, SCREEN_HEIGHT - 36), width=2, border_radius=12)
    surface.blit(vig, (0, 0))

    # Top-left tactical scope readout pill right under the top-left Health/Jetpack card
    badge_txt = f"SCOPE {zoom_lbl}  •  {local_player.current_weapon.name.upper()}  •  [{scope_key_label}] EXIT"
    lbl = fonts["small"].render(badge_txt, True, accent)
    bw = lbl.get_width() + 24
    pill = pygame.Surface((bw, 28), pygame.SRCALPHA)
    pygame.draw.rect(pill, (12, 17, 26, 215), (0, 0, bw, 28), border_radius=8)
    pygame.draw.rect(pill, accent, (0, 0, bw, 28), width=1, border_radius=8)
    surface.blit(pill, (14, 102))
    surface.blit(lbl, (26, 106))


def draw_hud(
    surface: pygame.Surface,
    local_player: Optional[Player],
    time_remaining: float,
    players: List[Player],
    kill_feed: List[str],
    fonts: Dict[str, pygame.font.Font],
    show_scoreboard: bool = False,
    room_code: Optional[str] = None,
    no_gravity: bool = False,
    scope_active: bool = False,
    key_labels: Optional[Dict[str, str]] = None,
    mobile_mode: bool = False,
) -> None:
    """Draw modern translucent tactical HUD, timer, kill feed, crosshair, and scoreboard."""
    small = fonts["small"]
    med = fonts["med"]
    big = fonts["big"]
    labels = key_labels or {}
    lbl_scope = labels.get("scope", "Z")
    lbl_melee = labels.get("melee", "F")
    lbl_grenade = labels.get("grenade", "G")
    lbl_swap = labels.get("swap", "Q")

    # Top-center match timer pill
    mins = int(time_remaining) // 60
    secs = int(time_remaining) % 60
    timer_glass = pygame.Surface((132, 38), pygame.SRCALPHA)
    pygame.draw.rect(timer_glass, (14, 19, 30, 215), (0, 0, 132, 38), border_radius=19)
    pygame.draw.rect(timer_glass, (*COLOR_PRIMARY, 160), (0, 0, 132, 38), width=1, border_radius=19)
    surface.blit(timer_glass, (SCREEN_WIDTH // 2 - 66, 12))
    ttxt = med.render(f"{mins:02d}:{secs:02d}", True, COLOR_TEXT)
    surface.blit(ttxt, ttxt.get_rect(center=(SCREEN_WIDTH // 2, 31)))

    if room_code:
        rc = small.render(f"ROOM {room_code}", True, COLOR_ACCENT)
        surface.blit(rc, (SCREEN_WIDTH // 2 - rc.get_width() // 2, 54))
    elif no_gravity:
        ng = small.render("NO GRAVITY • UNLIMITED JET", True, COLOR_ACCENT)
        surface.blit(ng, (SCREEN_WIDTH // 2 - ng.get_width() // 2, 54))

    # Top-right kill feed toasts neatly stacked beneath the top HUD bar
    for idx, msg in enumerate(kill_feed[-4:]):
        ktxt = small.render(msg, True, COLOR_TEXT)
        bw = ktxt.get_width() + 24
        bx = SCREEN_WIDTH - bw - 14
        by = 104 + idx * 28
        toast = pygame.Surface((bw, 24), pygame.SRCALPHA)
        pygame.draw.rect(toast, (14, 19, 30, 205), (0, 0, bw, 24), border_radius=6)
        pygame.draw.rect(toast, COLOR_ACCENT, (0, 4, 3, 16), border_radius=2)
        surface.blit(toast, (bx, by))
        surface.blit(ktxt, (bx + 11, by + 3))

    if local_player is not None:
        # Top-left Health & Jetpack Fuel glass card
        hud_card = pygame.Surface((266, 84), pygame.SRCALPHA)
        pygame.draw.rect(hud_card, (14, 19, 30, 215), (0, 0, 266, 84), border_radius=12)
        pygame.draw.rect(hud_card, (58, 76, 108, 210), (0, 0, 266, 84), width=1, border_radius=12)
        surface.blit(hud_card, (14, 12))

        hp_lbl = small.render(f"ARMOR HP   {local_player.hp}/{local_player.max_hp}", True, COLOR_TEXT)
        surface.blit(hp_lbl, (26, 20))
        pygame.draw.rect(surface, (24, 31, 46), (26, 40, 242, 12), border_radius=6)
        hp_w = int(242 * max(0.0, local_player.hp / max(1, local_player.max_hp)))
        hp_c = COLOR_SUCCESS if local_player.hp > 50 else (COLOR_WARNING if local_player.hp > 25 else COLOR_DANGER)
        if hp_w > 0:
            pygame.draw.rect(surface, hp_c, (26, 40, hp_w, 12), border_radius=6)

        if no_gravity:
            fuel_lbl = small.render("JETPACK   UNLIMITED (ZERO-G)", True, COLOR_ACCENT)
            surface.blit(fuel_lbl, (26, 58))
            pygame.draw.rect(surface, (24, 31, 46), (26, 78, 242, 9), border_radius=4)
            pygame.draw.rect(surface, COLOR_ACCENT, (26, 78, 242, 9), border_radius=4)
        elif local_player.unlimited_jetpack_timer > 0.0:
            secs_left = int(math.ceil(local_player.unlimited_jetpack_timer))
            fuel_lbl = small.render(f"JETPACK   UNLIMITED ({secs_left}s)", True, (90, 232, 255))
            surface.blit(fuel_lbl, (26, 58))
            pygame.draw.rect(surface, (24, 31, 46), (26, 78, 242, 9), border_radius=4)
            boost_w = int(242 * min(1.0, local_player.unlimited_jetpack_timer / 60.0))
            if boost_w > 0:
                pygame.draw.rect(surface, (58, 218, 255), (26, 78, boost_w, 9), border_radius=4)
        else:
            fuel_lbl = small.render(f"JETPACK    {int(local_player.jetpack.fuel)}%", True, COLOR_TEXT_DIM)
            surface.blit(fuel_lbl, (26, 58))
            pygame.draw.rect(surface, (24, 31, 46), (26, 78, 242, 9), border_radius=4)
            fuel_w = int(242 * local_player.jetpack.fuel_ratio)
            if fuel_w > 0:
                pygame.draw.rect(surface, COLOR_PRIMARY, (26, 78, fuel_w, 9), border_radius=4)

        if not mobile_mode:
            # Mini Militia Circular Scope, Melee & Grenade Action Buttons (PC Top Bar)
            mx_pos, my_pos = pygame.mouse.get_pos()

            # 0. Scope Zoom Button (behaves according to active gun)
            sc = SCOPE_BTN_CENTER
            s_hover = math.hypot(mx_pos - sc[0], my_pos - sc[1]) <= HUD_ACTION_RADIUS
            scope_tag = str(local_player.current_weapon.spec.get("scope_label", "1.5x"))
            s_accent = local_player.current_weapon.spec["color"]
            pygame.draw.circle(surface, (10, 14, 20), (sc[0], sc[1] + 3), HUD_ACTION_RADIUS)
            pygame.draw.circle(
                surface,
                (28, 54, 72) if scope_active else ((34, 46, 66) if s_hover else (20, 26, 38)),
                sc,
                HUD_ACTION_RADIUS,
            )
            pygame.draw.circle(
                surface,
                s_accent if (scope_active or s_hover) else (92, 148, 204),
                sc,
                HUD_ACTION_RADIUS,
                width=3 if (scope_active or s_hover) else 2,
            )
            pygame.draw.circle(surface, s_accent if scope_active else (188, 214, 240), (sc[0], sc[1] - 4), 10, width=2)
            pygame.draw.line(surface, s_accent if scope_active else (188, 214, 240), (sc[0] - 13, sc[1] - 4), (sc[0] + 13, sc[1] - 4), 1)
            pygame.draw.line(surface, s_accent if scope_active else (188, 214, 240), (sc[0], sc[1] - 17), (sc[0], sc[1] + 9), 1)
            z_txt = small.render(scope_tag, True, (18, 20, 26) if scope_active else s_accent)
            z_pill_w = z_txt.get_width() + 8
            z_pill = pygame.Rect(sc[0] + 16 - z_pill_w // 2, sc[1] - 28, z_pill_w, 16)
            pygame.draw.rect(surface, COLOR_ACCENT if scope_active else (14, 18, 26), z_pill, border_radius=8)
            surface.blit(z_txt, z_txt.get_rect(center=z_pill.center))
            s_key_lbl = small.render(f"[{lbl_scope}]", True, s_accent if scope_active else COLOR_TEXT_DIM)
            surface.blit(s_key_lbl, s_key_lbl.get_rect(center=(sc[0], sc[1] + 20)))

            # 1. Melee Attack Button
            mc = MELEE_BTN_CENTER
            m_hover = math.hypot(mx_pos - mc[0], my_pos - mc[1]) <= HUD_ACTION_RADIUS
            m_ready = local_player.melee_cooldown <= 0.0
            pygame.draw.circle(surface, (10, 14, 20), (mc[0], mc[1] + 3), HUD_ACTION_RADIUS)
            pygame.draw.circle(surface, (36, 46, 66) if m_hover else (20, 26, 38), mc, HUD_ACTION_RADIUS)
            pygame.draw.circle(
                surface,
                COLOR_ACCENT if m_hover else ((238, 86, 74) if m_ready else (74, 86, 108)),
                mc,
                HUD_ACTION_RADIUS,
                width=3 if m_hover else 2,
            )
            pygame.draw.polygon(
                surface,
                (226, 236, 248) if m_ready else (120, 130, 145),
                [(mc[0] - 8, mc[1] + 8), (mc[0] + 10, mc[1] - 12), (mc[0] + 14, mc[1] - 6), (mc[0] - 2, mc[1] + 12)],
            )
            pygame.draw.line(surface, (168, 108, 48), (mc[0] - 12, mc[1] + 12), (mc[0] - 4, mc[1] + 6), 4)
            if not m_ready:
                cd_ratio = min(1.0, local_player.melee_cooldown / MELEE_COOLDOWN)
                pygame.draw.arc(
                    surface,
                    (160, 180, 210),
                    (mc[0] - 26, mc[1] - 26, 52, 52),
                    math.pi / 2,
                    math.pi / 2 + math.tau * (1.0 - cd_ratio),
                    3,
                )
            m_key_lbl = small.render(f"[{lbl_melee}]", True, COLOR_ACCENT if m_ready else COLOR_TEXT_DIM)
            surface.blit(m_key_lbl, m_key_lbl.get_rect(center=(mc[0], mc[1] + 21)))

            # 2. Grenade Throw Button
            gc = GRENADE_BTN_CENTER
            g_hover = math.hypot(mx_pos - gc[0], my_pos - gc[1]) <= HUD_ACTION_RADIUS
            has_nade = local_player.grenades > 0
            pygame.draw.circle(surface, (10, 14, 20), (gc[0], gc[1] + 3), HUD_ACTION_RADIUS)
            pygame.draw.circle(surface, (36, 52, 38) if g_hover else (20, 26, 38), gc, HUD_ACTION_RADIUS)
            pygame.draw.circle(
                surface,
                COLOR_ACCENT if g_hover else ((92, 198, 112) if has_nade else (74, 86, 108)),
                gc,
                HUD_ACTION_RADIUS,
                width=3 if g_hover else 2,
            )
            g_body_col = (94, 152, 74) if has_nade else (76, 84, 94)
            pygame.draw.circle(surface, g_body_col, (gc[0], gc[1] + 1), 11)
            pygame.draw.circle(surface, (18, 22, 28), (gc[0], gc[1] + 1), 11, width=2)
            pygame.draw.rect(surface, (150, 160, 174), (gc[0] - 4, gc[1] - 14, 8, 5), border_radius=2)
            pygame.draw.arc(surface, COLOR_WARNING, (gc[0] + 1, gc[1] - 15, 10, 10), -0.4, 1.8, 2)
            g_cnt_col = COLOR_ACCENT if has_nade else COLOR_DANGER
            g_cnt = small.render(f"{local_player.grenades}", True, g_cnt_col)
            pygame.draw.circle(surface, (14, 18, 26), (gc[0] + 20, gc[1] - 20), 10)
            surface.blit(g_cnt, g_cnt.get_rect(center=(gc[0] + 20, gc[1] - 20)))
            g_key_lbl = small.render(f"[{lbl_grenade}]", True, COLOR_SUCCESS if has_nade else COLOR_TEXT_DIM)
            surface.blit(g_key_lbl, g_key_lbl.get_rect(center=(gc[0], gc[1] + 21)))

        # Top-right Weapon & Ammo glass card
        w = local_player.current_weapon
        w_card = pygame.Surface((258, 84), pygame.SRCALPHA)
        pygame.draw.rect(w_card, (14, 19, 30, 215), (0, 0, 258, 84), border_radius=12)
        pygame.draw.rect(w_card, (58, 76, 108, 210), (0, 0, 258, 84), width=1, border_radius=12)
        pygame.draw.rect(w_card, w.spec["color"], (0, 12, 4, 60), border_radius=2)
        surface.blit(w_card, (SCREEN_WIDTH - 272, 12))

        wx = SCREEN_WIDTH - 272
        wy = 12
        wname = med.render(w.name, True, w.spec["color"])
        surface.blit(wname, (wx + 14, wy + 10))
        if w.reloading:
            ammo_str = "RELOADING..."
            ammo_col = COLOR_WARNING
        else:
            res_str = "INF" if w.key == "pistol" else str(w.reserve_ammo)
            ammo_str = f"{w.ammo_in_mag} / {res_str}"
            ammo_col = COLOR_TEXT
        atxt = med.render(ammo_str, True, ammo_col)
        surface.blit(atxt, (wx + 14, wy + 44))

        qtxt = small.render("TAP SWAP" if mobile_mode else f"[{lbl_swap}] Swap", True, COLOR_TEXT_DIM)
        surface.blit(qtxt, (wx + 258 - qtxt.get_width() - 12, wy + 48))

        if not local_player.alive:
            banner_bg = pygame.Surface((380, 56), pygame.SRCALPHA)
            pygame.draw.rect(banner_bg, (14, 19, 30, 220), (0, 0, 380, 56), border_radius=14)
            pygame.draw.rect(banner_bg, COLOR_WARNING, (0, 0, 380, 56), width=1, border_radius=14)
            surface.blit(banner_bg, (SCREEN_WIDTH // 2 - 190, SCREEN_HEIGHT // 2 - 68))
            banner = med.render(f"RESPAWNING IN {local_player.respawn_timer:.1f}s", True, COLOR_WARNING)
            surface.blit(banner, banner.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 40)))

    # Scoreboard Overlay (TAB)
    if show_scoreboard:
        overlay = pygame.Surface((600, 360), pygame.SRCALPHA)
        pygame.draw.rect(overlay, (12, 16, 26, 238), (0, 0, 600, 360), border_radius=14)
        pygame.draw.rect(overlay, (*COLOR_PRIMARY, 200), (0, 0, 600, 360), width=1, border_radius=14)
        ox = SCREEN_WIDTH // 2 - 300
        oy = SCREEN_HEIGHT // 2 - 180
        surface.blit(overlay, (ox, oy))

        hdr = med.render("LIVE SCOREBOARD", True, COLOR_ACCENT)
        surface.blit(hdr, (ox + 24, oy + 18))
        cols = small.render("PLAYER                      KILLS    DEATHS    SCORE", True, COLOR_TEXT_DIM)
        surface.blit(cols, (ox + 24, oy + 58))
        pygame.draw.line(surface, (46, 58, 84), (ox + 24, oy + 82), (ox + 576, oy + 82), 1)

        ranked = sorted(players, key=lambda p: (p.kills, -p.deaths, p.score), reverse=True)
        for i, p in enumerate(ranked[:8]):
            ry = oy + 92 + i * 30
            col = COLOR_PRIMARY if (local_player and p.id == local_player.id) else COLOR_TEXT
            row = small.render(f"{p.name:<24}    {p.kills:>4}      {p.deaths:>4}     {p.score:>5}", True, col)
            surface.blit(row, (ox + 24, ry))

    if not mobile_mode:
        # Crisp Modern Tactical Crosshair (PC Mouse)
        mx, my = pygame.mouse.get_pos()
        pygame.draw.circle(surface, COLOR_PRIMARY, (mx, my), 11, width=1)
        pygame.draw.circle(surface, COLOR_ACCENT, (mx, my), 2)
        pygame.draw.line(surface, COLOR_ACCENT, (mx - 15, my), (mx - 6, my), 2)
        pygame.draw.line(surface, COLOR_ACCENT, (mx + 6, my), (mx + 15, my), 2)
        pygame.draw.line(surface, COLOR_ACCENT, (mx, my - 15), (mx, my - 6), 2)
        pygame.draw.line(surface, COLOR_ACCENT, (mx, my + 6), (mx, my + 15), 2)

