"""Runtime gameplay/audio configuration and interactive Settings & Controls UI screen."""

from dataclasses import dataclass
import os
import sys
from typing import Callable, Dict, List, Optional, Tuple

import pygame

from game.porattam_theme import HexCombatButton
from game.ui import Button, draw_panel, draw_pill
from settings import (
    COLOR_ACCENT,
    COLOR_BORDER,
    COLOR_PRIMARY,
    COLOR_SUCCESS,
    COLOR_TEXT,
    COLOR_TEXT_DIM,
    DEFAULT_BOT_COUNT,
    DEFAULT_KILL_LIMIT,
    DEFAULT_MATCH_TIME,
)

DIFFICULTY_LEVELS: List[Tuple[str, float]] = [
    ("Easy", 0.52),
    ("Normal", 0.75),
    ("Hard", 0.90),
    ("Insane", 1.00),
]
MATCH_TIME_OPTIONS: List[int] = [120, 180, 300, 480]
KILL_LIMIT_OPTIONS: List[int] = [10, 15, 25, 30]


INPUT_MODES: List[str] = ["auto", "pc", "mobile"]


def detect_mobile_device() -> bool:
    """Return True when running inside an Android / mobile Python environment."""
    return bool(
        sys.platform == "android"
        or os.environ.get("ANDROID_ROOT")
        or os.environ.get("KIVY_BUILD") == "android"
        or os.environ.get("PORATTAM_MOBILE") == "1"
    )


def format_key_name(key_code: int) -> str:
    """Return a clean uppercase label for a Pygame key constant."""
    name = pygame.key.name(key_code).upper()
    aliases = {
        "LEFT SHIFT": "LSHIFT",
        "RIGHT SHIFT": "RSHIFT",
        "LEFT CTRL": "LCTRL",
        "RIGHT CTRL": "RCTRL",
        "RETURN": "ENTER",
        "ESCAPE": "ESC",
    }
    return aliases.get(name, name)


@dataclass
class GameSettings:
    """User-configurable audio, match, and control bindings."""

    muted: bool = False
    volume: float = 0.8
    no_gravity: bool = False
    bot_count: int = DEFAULT_BOT_COUNT
    bot_difficulty: str = "Normal"
    match_time: int = DEFAULT_MATCH_TIME
    kill_limit: int = DEFAULT_KILL_LIMIT
    scope_hold: bool = False
    show_fps: bool = False
    input_mode: str = "auto"      # "auto" | "pc" | "mobile"
    touch_detected: bool = False

    key_left: int = pygame.K_a
    key_right: int = pygame.K_d
    key_up: int = pygame.K_w
    key_down: int = pygame.K_s
    key_reload: int = pygame.K_r
    key_melee: int = pygame.K_f
    key_grenade: int = pygame.K_g
    key_scope: int = pygame.K_z
    key_swap: int = pygame.K_q

    @property
    def difficulty_value(self) -> float:
        return next((v for label, v in DIFFICULTY_LEVELS if label == self.bot_difficulty), 0.75)

    def is_mobile_active(self) -> bool:
        if self.input_mode == "mobile":
            return True
        if self.input_mode == "pc":
            return False
        return detect_mobile_device() or self.touch_detected

    def reset_defaults(self) -> None:
        defaults = GameSettings()
        for field_name in defaults.__dataclass_fields__:
            setattr(self, field_name, getattr(defaults, field_name))


class SettingsScreen:
    """Full Settings & Keyboard/Mouse Control Specifications screen."""

    def __init__(
        self,
        settings_obj: GameSettings,
        on_apply: Callable[[], None],
        on_back: Callable[[], None],
    ) -> None:
        self.cfg = settings_obj
        self.on_apply = on_apply
        self.on_back = on_back
        self.listening_field: Optional[str] = None
        self.status_hint = "Click any option to adjust, or click a key badge to rebind."

        # Left Panel: Audio, Device Input Mode & Match Controls (10 cleanly spaced rows)
        lx = 356
        self.input_mode_btn = Button((lx, 166, 218, 32), "", self._cycle_input_mode)
        self.sound_btn = Button((lx, 209, 218, 32), "", self._toggle_mute)
        self.vol_down_btn = Button((lx, 252, 48, 32), "-", lambda: self._step_volume(-0.1))
        self.vol_up_btn = Button((lx + 170, 252, 48, 32), "+", lambda: self._step_volume(0.1))
        self.grav_btn = Button((lx, 295, 218, 32), "", self._toggle_gravity)
        self.scope_mode_btn = Button((lx, 338, 218, 32), "", self._toggle_scope_mode)
        self.time_btn = Button((lx, 381, 218, 32), "", self._cycle_time)
        self.kills_btn = Button((lx, 424, 218, 32), "", self._cycle_kills)
        self.bots_down_btn = Button((lx, 467, 48, 32), "-", lambda: self._step_bots(-1))
        self.bots_up_btn = Button((lx + 170, 467, 48, 32), "+", lambda: self._step_bots(1))
        self.diff_btn = Button((lx, 510, 218, 32), "", self._cycle_difficulty)
        self.fps_btn = Button((lx, 553, 218, 32), "", self._toggle_fps)

        self.buttons: List[Button] = [
            self.input_mode_btn,
            self.sound_btn,
            self.vol_down_btn,
            self.vol_up_btn,
            self.grav_btn,
            self.scope_mode_btn,
            self.time_btn,
            self.kills_btn,
            self.bots_down_btn,
            self.bots_up_btn,
            self.diff_btn,
            self.fps_btn,
        ]

        # Right Panel: Rebindable Key Specification rows
        self.key_rows: List[Tuple[str, str, str, pygame.Rect]] = []
        specs = [
            ("key_left", "Move Left", "or Left Arrow"),
            ("key_right", "Move Right", "or Right Arrow"),
            ("key_up", "Jump / Jetpack", "or Space / Up / R-Click"),
            ("key_down", "Descend (Zero-G)", "or Down Arrow"),
            ("key_scope", "Scope (Map Zoom)", "or C / M-Click / HUD"),
            ("key_melee", "Melee Attack", "or V / HUD Knife"),
            ("key_grenade", "Throw Grenade", "or E / HUD Grenade"),
            ("key_reload", "Reload Weapon", "auto when empty"),
            ("key_swap", "Switch Weapon", "or 1 / 2 / Wheel"),
        ]
        for idx, (attr, label, extra) in enumerate(specs):
            ry = 172 + idx * 42
            self.key_rows.append((attr, label, extra, pygame.Rect(1026, ry, 176, 32)))

        self.reset_btn = HexCombatButton((56, 634, 250, 52), "RESET DEFAULTS", self._reset_all, scheme="green", shape="corner")
        self.save_btn = HexCombatButton((974, 634, 250, 52), "APPLY & BACK", self._close, scheme="orange", shape="corner")

    def _cycle_input_mode(self) -> None:
        idx = INPUT_MODES.index(self.cfg.input_mode) if self.cfg.input_mode in INPUT_MODES else 0
        self.cfg.input_mode = INPUT_MODES[(idx + 1) % len(INPUT_MODES)]
        self.on_apply()

    def _toggle_mute(self) -> None:
        self.cfg.muted = not self.cfg.muted
        self.on_apply()

    def _step_volume(self, delta: float) -> None:
        self.cfg.volume = round(max(0.0, min(1.0, self.cfg.volume + delta)), 1)
        if self.cfg.volume > 0.0 and self.cfg.muted:
            self.cfg.muted = False
        self.on_apply()

    def _toggle_gravity(self) -> None:
        self.cfg.no_gravity = not self.cfg.no_gravity
        self.on_apply()

    def _toggle_scope_mode(self) -> None:
        self.cfg.scope_hold = not self.cfg.scope_hold
        self.on_apply()

    def _cycle_time(self) -> None:
        idx = MATCH_TIME_OPTIONS.index(self.cfg.match_time) if self.cfg.match_time in MATCH_TIME_OPTIONS else 1
        self.cfg.match_time = MATCH_TIME_OPTIONS[(idx + 1) % len(MATCH_TIME_OPTIONS)]
        self.on_apply()

    def _cycle_kills(self) -> None:
        idx = KILL_LIMIT_OPTIONS.index(self.cfg.kill_limit) if self.cfg.kill_limit in KILL_LIMIT_OPTIONS else 1
        self.cfg.kill_limit = KILL_LIMIT_OPTIONS[(idx + 1) % len(KILL_LIMIT_OPTIONS)]
        self.on_apply()

    def _step_bots(self, delta: int) -> None:
        self.cfg.bot_count = max(1, min(6, self.cfg.bot_count + delta))
        self.on_apply()

    def _cycle_difficulty(self) -> None:
        names = [n for n, _ in DIFFICULTY_LEVELS]
        idx = names.index(self.cfg.bot_difficulty) if self.cfg.bot_difficulty in names else 1
        self.cfg.bot_difficulty = names[(idx + 1) % len(names)]
        self.on_apply()

    def _toggle_fps(self) -> None:
        self.cfg.show_fps = not self.cfg.show_fps
        self.on_apply()

    def _reset_all(self) -> None:
        self.cfg.reset_defaults()
        self.listening_field = None
        self.status_hint = "Restored all settings and keybindings to defaults."
        self.on_apply()

    def _close(self) -> None:
        self.listening_field = None
        self.on_apply()
        self.on_back()

    def handle_event(self, event: pygame.event.Event) -> bool:
        if self.listening_field is not None:
            if event.type == pygame.KEYDOWN:
                if event.key != pygame.K_ESCAPE:
                    setattr(self.cfg, self.listening_field, event.key)
                    self.status_hint = f"Bound control to [{format_key_name(event.key)}]."
                    self.on_apply()
                else:
                    self.status_hint = "Rebind cancelled."
                self.listening_field = None
                return True
            if event.type == pygame.MOUSEBUTTONDOWN:
                self.listening_field = None
                self.status_hint = "Rebind cancelled."
                return True
            return False

        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._close()
            return True

        for b in self.buttons:
            if b.handle_event(event):
                return True

        if self.reset_btn.handle_event(event):
            return True
        if self.save_btn.handle_event(event):
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for attr, label, _, rect in self.key_rows:
                if rect.collidepoint(event.pos):
                    self.listening_field = attr
                    self.status_hint = f"Press any keyboard key for '{label}' (ESC cancels)..."
                    return True
        return False

    def draw(self, surface: pygame.Surface, bg_surface: pygame.Surface, fonts: Dict[str, pygame.font.Font]) -> None:
        surface.blit(bg_surface, (0, 0))
        surface.blit(fonts["big"].render("SETTINGS  &  CONTROLS", True, COLOR_TEXT), (56, 32))
        draw_pill(surface, (456, 40), "AUDIO • MATCH • KEYBOARD SPECS", fonts["tiny"], (24, 48, 82), COLOR_PRIMARY, COLOR_PRIMARY)

        # Refresh dynamic button labels before drawing
        mode_labels = {
            "auto": f"AUTO ({'MOBILE' if self.cfg.is_mobile_active() else 'PC'})",
            "pc": "PC (KEY + MOUSE)",
            "mobile": "MOBILE (DUAL STICK)",
        }
        self.input_mode_btn.label = mode_labels.get(self.cfg.input_mode, "AUTO")
        self.sound_btn.label = "MUTED" if self.cfg.muted else "ENABLED"
        self.grav_btn.label = "NO GRAVITY (UNLIM JET)" if self.cfg.no_gravity else "NORMAL GRAVITY"
        self.scope_mode_btn.label = "HOLD TO SCOPE" if self.cfg.scope_hold else "TOGGLE SCOPE"
        self.time_btn.label = f"{self.cfg.match_time // 60} MINUTES"
        self.kills_btn.label = f"{self.cfg.kill_limit} KILLS"
        self.diff_btn.label = self.cfg.bot_difficulty.upper()
        self.fps_btn.label = "ON" if self.cfg.show_fps else "OFF"

        # Left Panel: Audio & Match Settings
        draw_panel(surface, (44, 102, 560, 514), "Device, Audio & Gameplay Settings", fonts["med"], accent_color=COLOR_ACCENT)
        left_labels = [
            (172, "Device Controls Mode"),
            (215, "Sound Effects"),
            (258, "Master Volume"),
            (301, "Default Gravity Mode"),
            (344, "Scope Activation"),
            (387, "Match Duration"),
            (430, "Victory Kill Limit"),
            (473, "Local AI Bots"),
            (516, "Bot AI Difficulty"),
            (559, "Show Live FPS Counter"),
        ]
        for ly, text in left_labels:
            surface.blit(fonts["small"].render(text, True, COLOR_TEXT), (70, ly))

        for b in self.buttons:
            b.draw(surface, fonts["tiny"])

        vol_txt = fonts["small"].render(f"{int(round(self.cfg.volume * 100))}%", True, COLOR_ACCENT)
        surface.blit(vol_txt, vol_txt.get_rect(center=(465, 268)))
        bots_txt = fonts["small"].render(f"{self.cfg.bot_count} Bots", True, COLOR_ACCENT)
        surface.blit(bots_txt, bots_txt.get_rect(center=(465, 483)))

        # Right Panel: Keyboard & Mouse Specifications (Interactive Rebinding)
        draw_panel(surface, (628, 102, 598, 514), "Keyboard & Mouse Specifications", fonts["med"], accent_color=COLOR_PRIMARY)
        mouse_pos = pygame.mouse.get_pos()

        for idx, (attr, label, extra, rect) in enumerate(self.key_rows):
            if idx % 2 == 0:
                pygame.draw.rect(surface, (26, 34, 50), (648, rect.y - 4, 558, 38), border_radius=8)
            surface.blit(fonts["small"].render(label, True, COLOR_TEXT), (660, rect.y + 5))
            surface.blit(fonts["tiny"].render(extra, True, COLOR_TEXT_DIM), (836, rect.y + 8))

            is_listening = self.listening_field == attr
            hovered = rect.collidepoint(mouse_pos)
            fill_col = (68, 50, 20) if is_listening else ((36, 52, 76) if hovered else (18, 25, 38))
            rim_col = COLOR_ACCENT if (is_listening or hovered) else COLOR_BORDER
            pygame.draw.rect(surface, fill_col, rect, border_radius=8)
            pygame.draw.rect(surface, rim_col, rect, width=2 if is_listening else 1, border_radius=8)

            key_str = "PRESS KEY..." if is_listening else format_key_name(getattr(self.cfg, attr))
            ktxt = fonts["tiny"].render(key_str, True, COLOR_ACCENT if is_listening else COLOR_TEXT)
            surface.blit(ktxt, ktxt.get_rect(center=rect.center))

        # Fixed Mouse / HUD shortcuts footer inside Right Panel
        pygame.draw.line(surface, (46, 58, 82), (648, 556), (1206, 556), 1)
        m1 = fonts["tiny"].render("Aim & Shoot: Mouse + Left Click   •   Scoreboard: TAB   •   Pause/Exit: ESC", True, COLOR_SUCCESS)
        surface.blit(m1, m1.get_rect(center=(927, 578)))
        m2 = fonts["tiny"].render("Top HUD Clickable Buttons: Scope [Z]  •  Melee [F]  •  Grenade [G]", True, COLOR_TEXT_DIM)
        surface.blit(m2, m2.get_rect(center=(927, 598)))

        # Bottom Controls & Status Hint
        hint_col = COLOR_ACCENT if self.listening_field else COLOR_TEXT_DIM
        ht = fonts["small"].render(self.status_hint, True, hint_col)
        surface.blit(ht, ht.get_rect(center=(640, 660)))
        self.reset_btn.draw(surface, fonts["small"])
        self.save_btn.draw(surface, fonts["small"])
