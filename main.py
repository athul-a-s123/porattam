"""Porattam - Unified Kerala Combat Arena entry point, splash intro, tap-to-start, and menu controller."""

import math
import socket
from typing import Dict, List, Optional, Tuple

import pygame

from customization.character_editor import CharacterEditorScreen
from database.models import Database, PlayerProfile
from game.audio import SoundManager
from game.character_3d import reset_character_3d_rig
from game.map import MAP_LIST
from game.match import LocalMatchSession, MultiplayerMatchView
from game.player import Player
from game.porattam_theme import (
    DockTileButton,
    HexCombatButton,
    IntroSplash,
    get_theme_assets,
    reset_theme_assets,
)
from game.renderer import FaceSurfaceCache, draw_player_character
from game.ui import (
    Button,
    TextInput,
    draw_map_preview,
    draw_panel,
    draw_pill,
)
from game.user_settings import GameSettings, SettingsScreen
from multiplayer.client import MultiplayerClient, normalize_ws_uri
from multiplayer.server import EmbeddedServer
from settings import (
    COLOR_ACCENT,
    COLOR_BORDER,
    COLOR_DANGER,
    COLOR_GREEN,
    COLOR_PRIMARY,
    COLOR_PURPLE,
    COLOR_SUCCESS,
    COLOR_TEXT,
    COLOR_TEXT_DIM,
    COLOR_WARNING,
    DEFAULT_BOT_COUNT,
    DEFAULT_PUBLIC_SERVER_URL,
    DEFAULT_SERVER_PORT,
    FPS,
    GAME_TITLE,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    VERSION,
    WEAPONS,
)


def _get_local_ip() -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except Exception:
        return "127.0.0.1"


class FaceStrikeApp:
    """Main application state machine: Intro ('made by nobody :)') -> Tap To Start -> Porattam UI."""

    def __init__(self) -> None:
        pygame.init()
        try:
            self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SCALED | pygame.RESIZABLE)
        except pygame.error:
            self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption(f"{GAME_TITLE} v{VERSION}")
        self.clock = pygame.time.Clock()

        self.fonts: Dict[str, pygame.font.Font] = {
            "tiny": pygame.font.SysFont("segoeui", 13, bold=True),
            "small": pygame.font.SysFont("segoeui", 16, bold=True),
            "mono": pygame.font.SysFont("consolas", 16),
            "med": pygame.font.SysFont("segoeui", 22, bold=True),
            "big": pygame.font.SysFont("segoeui", 32, bold=True),
            "title": pygame.font.SysFont("segoeui", 44, bold=True),
            "intro": pygame.font.SysFont("segoeui", 40, bold=True),
        }

        reset_theme_assets()
        reset_character_3d_rig()
        self.theme = get_theme_assets()
        if self.theme.window_icon is not None:
            pygame.display.set_icon(self.theme.window_icon)

        self.db = Database()
        self.audio = SoundManager()
        self.face_cache = FaceSurfaceCache()
        self.profile: PlayerProfile = self.db.create_guest_profile("Player 01")

        self.game_settings = GameSettings()
        self.selected_map_idx = 0
        self.bot_count = self.game_settings.bot_count
        self.no_gravity_mode: bool = self.game_settings.no_gravity

        # Startup flow: intro ("MADE BY NOBODY") -> directly to Mini Militia menu
        self.intro = IntroSplash(fade_in=1.1, hold=1.0, fade_out=1.1)
        self.state = "intro"
        self.status_msg = ""
        self.status_color = COLOR_ACCENT
        self.running = True

        self.editor: Optional[CharacterEditorScreen] = None
        self.settings_screen: Optional[SettingsScreen] = None
        self.local_match: Optional[LocalMatchSession] = None
        self.mp_match: Optional[MultiplayerMatchView] = None
        self.embedded_server: Optional[EmbeddedServer] = None
        self.mp_client = MultiplayerClient()
        self.local_ip = _get_local_ip()

        self._init_menu_widgets()
        self._init_local_setup_widgets()
        self._init_auth_widgets()
        self._init_mp_widgets()
        self._apply_settings()

    def _init_menu_widgets(self) -> None:
        # 4 Corner green buttons + 3 Center stacked buttons (Orange Quick Play, Green Online & Practice)
        self.menu_hex_buttons: List[HexCombatButton] = [
            HexCombatButton((18, 22, 182, 92), "PRO PACK", self._open_pro_pack, scheme="green", shape="corner"),
            HexCombatButton((1080, 22, 182, 92), "LOGIN", lambda: self._set_state("auth"), scheme="green", shape="corner"),
            HexCombatButton((454, 386, 372, 82), "QUICK PLAY", self._start_local_match, scheme="orange", shape="top_trap"),
            HexCombatButton((454, 482, 372, 82), "PLAY ONLINE", self._open_mp_hub, scheme="green", shape="mid_rect"),
            HexCombatButton((454, 578, 372, 82), "PRACTICE (LOCAL)", self._open_local_setup, scheme="green", shape="bot_trap"),
            HexCombatButton((18, 604, 182, 92), "SETTINGS", self._open_settings, scheme="green", shape="corner"),
            HexCombatButton((1080, 604, 182, 92), "AVATAR", self._open_editor, scheme="green", shape="corner"),
        ]
        self.pro_pack_gravity_btn = HexCombatButton((430, 398, 420, 64), "ZERO-G JETPACK: OFF", self._toggle_no_gravity, scheme="green", shape="corner")
        self.pro_pack_buttons: List[HexCombatButton] = [
            self.pro_pack_gravity_btn,
            HexCombatButton((430, 484, 420, 68), "DEPLOY PRO ARENA", self._start_local_match, scheme="orange", shape="top_trap"),
            HexCombatButton((56, 624, 190, 56), "BACK", lambda: self._set_state("menu"), scheme="green", shape="corner"),
        ]

    def _init_local_setup_widgets(self) -> None:
        self.local_gravity_btn = HexCombatButton((310, 466, 376, 48), "GRAVITY: NORMAL", self._toggle_no_gravity, scheme="green", shape="corner")
        self.local_setup_buttons = [
            self.local_gravity_btn,
            Button((738, 470, 46, 40), "-", lambda: self._change_bots(-1)),
            Button((918, 470, 46, 40), "+", lambda: self._change_bots(1)),
            HexCombatButton((460, 574, 360, 64), "DEPLOY TO BATTLE", self._start_local_match, scheme="orange", shape="top_trap"),
            HexCombatButton((56, 624, 190, 54), "BACK", lambda: self._set_state("menu"), scheme="green", shape="corner"),
        ]

    def _init_auth_widgets(self) -> None:
        cx = 680
        self.auth_user = TextInput((cx, 192, 410, 44), "Enter username (3-18 chars)", label="USERNAME")
        self.auth_pass = TextInput((cx, 274, 410, 44), "Enter password (4+ chars)", password=True, label="PASSWORD")
        self.auth_guest = TextInput((cx, 448, 410, 44), "Enter guest callsign", initial="Player 01", label="GUEST CALLSIGN")

        self.auth_buttons = [
            HexCombatButton((cx, 338, 198, 52), "SIGN IN", self._do_login, scheme="orange", shape="corner"),
            HexCombatButton((cx + 212, 338, 198, 52), "REGISTER", self._do_register, scheme="green", shape="corner"),
            HexCombatButton((cx, 512, 410, 54), "USE GUEST PROFILE", self._do_guest, scheme="green", shape="corner"),
            HexCombatButton((56, 624, 190, 54), "BACK", lambda: self._set_state("menu"), scheme="green", shape="corner"),
        ]

    def _init_mp_widgets(self) -> None:
        self.mp_server_input = TextInput(
            (108, 250, 390, 44),
            "Host:Port or Public URL (e.g. porattam.onrender.com)",
            initial=DEFAULT_PUBLIC_SERVER_URL,
            max_len=84,
            label="SERVER ADDRESS (HOST:PORT OR WSS URL)",
        )
        self.mp_code_input = TextInput(
            (694, 250, 260, 44),
            "e.g. F7K9M2",
            max_len=8,
            label="6-CHARACTER ROOM CODE",
        )
        self.mp_hub_buttons = [
            HexCombatButton((108, 320, 390, 58), "HOST PRIVATE ROOM", self._host_and_create_room, scheme="orange", shape="corner"),
            HexCombatButton((108, 394, 390, 52), "CREATE ON SERVER ABOVE", self._create_remote_room, scheme="green", shape="corner"),
            HexCombatButton((694, 320, 390, 58), "JOIN BY CODE", self._join_remote_room, scheme="orange", shape="corner"),
            HexCombatButton((56, 624, 190, 54), "BACK", lambda: self._set_state("menu"), scheme="green", shape="corner"),
        ]
        self.mp_lobby_buttons = [
            HexCombatButton((876, 220, 290, 54), "READY / UNREADY", self._toggle_ready, scheme="green", shape="corner"),
            HexCombatButton((876, 292, 290, 54), "TOGGLE GRAVITY (HOST)", self._toggle_lobby_mode, scheme="green", shape="corner"),
            HexCombatButton((876, 376, 290, 66), "START MATCH", self._start_mp_match, scheme="orange", shape="top_trap"),
            HexCombatButton((876, 562, 290, 54), "LEAVE ROOM", self._leave_mp_room, scheme="green", shape="corner"),
        ]
        self.lb_back_btn = HexCombatButton((56, 624, 190, 54), "BACK", lambda: self._set_state("menu"), scheme="green", shape="corner")

    def _set_state(self, new_state: str, msg: str = "", col: Tuple[int, int, int] = COLOR_ACCENT) -> None:
        self.state = new_state
        self.status_msg = msg
        self.status_color = col
        is_pc_match = new_state in ("local_match", "mp_match") and not self.game_settings.is_mobile_active()
        pygame.mouse.set_visible(not is_pc_match)

    def _apply_settings(self) -> None:
        self.audio.muted = self.game_settings.muted
        self.audio.master_volume = self.game_settings.volume
        self.no_gravity_mode = self.game_settings.no_gravity
        self.bot_count = self.game_settings.bot_count
        self.local_gravity_btn.label = "GRAVITY: OFF (UNLIMITED JET)" if self.no_gravity_mode else "GRAVITY: NORMAL"
        self.pro_pack_gravity_btn.label = "ZERO-G JETPACK: ON" if self.no_gravity_mode else "ZERO-G JETPACK: OFF"

    def _open_settings(self) -> None:
        self.game_settings.no_gravity = self.no_gravity_mode
        self.game_settings.bot_count = self.bot_count
        self.settings_screen = SettingsScreen(
            self.game_settings,
            on_apply=self._apply_settings,
            on_back=lambda: self._set_state("menu", "Settings applied!", COLOR_SUCCESS),
        )
        self._set_state("settings")

    def _quit_game(self) -> None:
        self.running = False

    def _do_login(self) -> None:
        ok, msg, prof = self.db.login_account(self.auth_user.text, self.auth_pass.text)
        if ok and prof:
            self.profile = prof
            self.face_cache.clear()
            self._set_state("menu", f"Welcome back, {prof.username}!", COLOR_SUCCESS)
        else:
            self.status_msg = msg
            self.status_color = COLOR_DANGER

    def _do_register(self) -> None:
        ok, msg, prof = self.db.register_account(self.auth_user.text, self.auth_pass.text)
        if ok and prof:
            self.profile = prof
            self.face_cache.clear()
            self._set_state("menu", "Account created! Customize your avatar anytime.", COLOR_SUCCESS)
        else:
            self.status_msg = msg
            self.status_color = COLOR_DANGER

    def _do_guest(self) -> None:
        self.profile = self.db.create_guest_profile(self.auth_guest.text)
        self.face_cache.clear()
        self._set_state("menu", f"Active profile: {self.profile.username}", COLOR_ACCENT)

    def _toggle_no_gravity(self) -> None:
        self.no_gravity_mode = not self.no_gravity_mode
        self.game_settings.no_gravity = self.no_gravity_mode
        self.local_gravity_btn.label = "GRAVITY: OFF (UNLIMITED JET)" if self.no_gravity_mode else "GRAVITY: NORMAL"
        self.pro_pack_gravity_btn.label = "ZERO-G JETPACK: ON" if self.no_gravity_mode else "ZERO-G JETPACK: OFF"

    def _change_bots(self, delta: int) -> None:
        self.bot_count = max(1, min(6, self.bot_count + delta))
        self.game_settings.bot_count = self.bot_count

    def _open_local_setup(self) -> None:
        self._set_state("local_setup")

    def _open_editor(self) -> None:
        self.editor = CharacterEditorScreen(self.profile, self.db, self.face_cache)
        self._set_state("editor")

    def _open_pro_pack(self) -> None:
        self._set_state("pro_pack")

    def _open_leaderboard(self) -> None:
        self._set_state("leaderboard")

    def _start_local_match(self) -> None:
        map_key = MAP_LIST[self.selected_map_idx][0]
        self.local_match = LocalMatchSession(
            profile=self.profile,
            map_key=map_key,
            bot_count=self.bot_count,
            db=self.db,
            audio=self.audio,
            face_cache=self.face_cache,
            no_gravity=self.no_gravity_mode,
            game_settings=self.game_settings,
        )
        self._set_state("local_match")

    def _open_mp_hub(self) -> None:
        self._set_state("mp_hub", f"Your LAN IP: {self.local_ip} (share with friends on your network)")

    def _parse_ws_uri(self) -> str:
        return normalize_ws_uri(
            self.mp_server_input.text,
            default_host_port=f"127.0.0.1:{DEFAULT_SERVER_PORT}",
        )

    def _host_and_create_room(self) -> None:
        if self.embedded_server is None:
            self.embedded_server = EmbeddedServer(host="0.0.0.0", port=DEFAULT_SERVER_PORT)
        port = self.embedded_server.start()
        self.mp_server_input.text = f"127.0.0.1:{port}"
        ok, msg = self.mp_client.connect(f"ws://127.0.0.1:{port}")
        if not ok:
            self.status_msg = msg
            self.status_color = COLOR_DANGER
            return
        map_key = MAP_LIST[self.selected_map_idx][0]
        self.mp_client.create_room(
            name=self.profile.username,
            suit_color=self.profile.suit_color,
            jetpack_color=self.profile.jetpack_color,
            map_key=map_key,
            face_path=self.profile.face_path,
            no_gravity=self.no_gravity_mode,
        )
        self._set_state("mp_lobby", f"Hosting on {self.local_ip}:{port}. Share the Room Code!")

    def _create_remote_room(self) -> None:
        ok, msg = self.mp_client.connect(self._parse_ws_uri())
        if not ok:
            self.status_msg = msg
            self.status_color = COLOR_DANGER
            return
        map_key = MAP_LIST[self.selected_map_idx][0]
        self.mp_client.create_room(
            name=self.profile.username,
            suit_color=self.profile.suit_color,
            jetpack_color=self.profile.jetpack_color,
            map_key=map_key,
            face_path=self.profile.face_path,
            no_gravity=self.no_gravity_mode,
        )
        self._set_state("mp_lobby", "Room created!")

    def _join_remote_room(self) -> None:
        code = self.mp_code_input.text.strip().upper()
        if len(code) < 4:
            self.status_msg = "Enter a valid room code."
            self.status_color = COLOR_DANGER
            return
        ok, msg = self.mp_client.connect(self._parse_ws_uri())
        if not ok:
            self.status_msg = msg
            self.status_color = COLOR_DANGER
            return
        self.mp_client.join_room(
            code=code,
            name=self.profile.username,
            suit_color=self.profile.suit_color,
            jetpack_color=self.profile.jetpack_color,
            face_path=self.profile.face_path,
        )
        self._set_state("mp_lobby", f"Joining room {code}...")

    def _toggle_ready(self) -> None:
        lobby, _, _ = self.mp_client.get_state()
        if not lobby:
            return
        me = next((m for m in lobby.get("members", []) if m["player_id"] == self.mp_client.player_id), None)
        if me:
            self.mp_client.set_ready(not me.get("ready", False))

    def _toggle_lobby_mode(self) -> None:
        lobby, _, _ = self.mp_client.get_state()
        if not lobby or lobby.get("host_id") != self.mp_client.player_id:
            return
        cur = bool(lobby.get("no_gravity", False))
        self.mp_client.set_mode(not cur)

    def _start_mp_match(self) -> None:
        self.mp_client.start_match()

    def _leave_mp_room(self) -> None:
        self.mp_client.leave_room()
        self.mp_client.disconnect()
        self._set_state("mp_hub", "Left room.")

    def run(self) -> None:
        time_sec = 0.0
        while self.running:
            dt = min(0.05, self.clock.tick(FPS) / 1000.0)
            time_sec += dt
            events = pygame.event.get()

            for ev in events:
                if ev.type == pygame.QUIT:
                    self.running = False
                    break
                if ev.type == pygame.FINGERDOWN:
                    self.game_settings.touch_detected = True
                self._dispatch_event(ev)

            self._update(dt, events)
            self._draw(time_sec)
            pygame.display.flip()

        self.mp_client.disconnect()
        if self.embedded_server is not None:
            self.embedded_server.stop()
        pygame.quit()

    def _dispatch_event(self, ev: pygame.event.Event) -> None:
        if self.state not in ("local_match", "mp_match"):
            if ev.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP) and getattr(ev, "touch", False):
                return
            if ev.type == pygame.FINGERDOWN:
                self.game_settings.touch_detected = True
                ev = pygame.event.Event(
                    pygame.MOUSEBUTTONDOWN,
                    button=1,
                    pos=(int(ev.x * SCREEN_WIDTH), int(ev.y * SCREEN_HEIGHT)),
                )
            elif ev.type == pygame.FINGERUP:
                ev = pygame.event.Event(
                    pygame.MOUSEBUTTONUP,
                    button=1,
                    pos=(int(ev.x * SCREEN_WIDTH), int(ev.y * SCREEN_HEIGHT)),
                )

        if self.state == "intro":
            if ev.type in (pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN, pygame.FINGERDOWN):
                self.intro.skip()
                self._set_state("menu")

        elif self.state == "menu":
            for b in self.menu_hex_buttons:
                if b.handle_event(ev):
                    self.audio.play("ui", 0.4)
                    return

        elif self.state == "pro_pack":
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                self._set_state("menu")
                return
            for b in self.pro_pack_buttons:
                if b.handle_event(ev):
                    self.audio.play("ui", 0.4)

        elif self.state == "settings" and self.settings_screen:
            if self.settings_screen.handle_event(ev):
                self.audio.play("ui", 0.4)

        elif self.state == "local_setup":
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                self._set_state("menu")
                return
            for b in self.local_setup_buttons:
                if b.handle_event(ev):
                    self.audio.play("ui", 0.4)

        elif self.state == "auth":
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                self._set_state("menu")
                return
            self.auth_user.handle_event(ev)
            self.auth_pass.handle_event(ev)
            self.auth_guest.handle_event(ev)
            for b in self.auth_buttons:
                if b.handle_event(ev):
                    self.audio.play("ui", 0.4)

        elif self.state == "editor" and self.editor:
            self.editor.handle_event(ev)

        elif self.state == "leaderboard":
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                self._set_state("menu")
                return
            if self.lb_back_btn.handle_event(ev):
                self.audio.play("ui", 0.4)

        elif self.state == "mp_hub":
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                self._set_state("menu")
                return
            self.mp_server_input.handle_event(ev)
            self.mp_code_input.handle_event(ev)
            for b in self.mp_hub_buttons:
                if b.handle_event(ev):
                    self.audio.play("ui", 0.4)

        elif self.state == "mp_lobby":
            for b in self.mp_lobby_buttons:
                if b.handle_event(ev):
                    self.audio.play("ui", 0.4)

    def _update(self, dt: float, events: List[pygame.event.Event]) -> None:
        if self.state == "intro":
            self.intro.update(dt)
            if self.intro.finished:
                self._set_state("menu")

        elif self.state == "editor" and self.editor and self.editor.done:
            self.editor = None
            self._set_state("menu", "Character loadout saved!", COLOR_SUCCESS)

        elif self.state == "local_match" and self.local_match:
            self.local_match.update(dt, events)
            if self.local_match.aborted:
                self.local_match = None
                self._set_state("menu")

        elif self.state == "mp_lobby":
            lobby, _, err = self.mp_client.get_state()
            if err:
                self.status_msg = err
                self.status_color = COLOR_DANGER
            if lobby and lobby.get("state") == "playing":
                self.mp_match = MultiplayerMatchView(
                    client=self.mp_client,
                    profile=self.profile,
                    db=self.db,
                    audio=self.audio,
                    face_cache=self.face_cache,
                    lobby_data=lobby,
                    game_settings=self.game_settings,
                )
                self._set_state("mp_match")

        elif self.state == "mp_match" and self.mp_match:
            self.mp_match.update(dt, events)
            if self.mp_match.aborted:
                self.mp_match = None
                self._leave_mp_room()

    def _draw(self, time_sec: float) -> None:
        if self.state == "intro":
            self.intro.draw(self.screen, self.fonts["intro"], self.fonts["small"])
        elif self.state == "menu":
            self._draw_menu(time_sec)
        elif self.state == "pro_pack":
            self._draw_pro_pack(time_sec)
        elif self.state == "local_setup":
            self._draw_local_setup(time_sec)
        elif self.state == "auth":
            self._draw_auth(time_sec)
        elif self.state == "editor" and self.editor:
            self.editor.draw(self.screen, self.fonts, time_sec)
        elif self.state == "local_match" and self.local_match:
            self.local_match.draw(self.screen, self.fonts, time_sec)
        elif self.state == "mp_hub":
            self._draw_mp_hub(time_sec)
        elif self.state == "mp_lobby":
            self._draw_mp_lobby(time_sec)
        elif self.state == "mp_match" and self.mp_match:
            self.mp_match.draw(self.screen, self.fonts, time_sec)
        elif self.state == "leaderboard":
            self._draw_leaderboard(time_sec)
        elif self.state == "settings" and self.settings_screen:
            self.settings_screen.draw(self.screen, self.theme.screen_bg, self.fonts)

        if self.game_settings.show_fps:
            fps_val = int(self.clock.get_fps()) or FPS
            fps_lbl = self.fonts["tiny"].render(f"{fps_val} FPS", True, COLOR_SUCCESS)
            self.screen.blit(fps_lbl, (14, SCREEN_HEIGHT - 24))

    def _draw_menu(self, time_sec: float) -> None:
        self.screen.blit(self.theme.menu_bg, (0, 0))

        # Top-Center Porattam 3D Commando Character & PORATTAM Logo
        self.screen.blit(
            self.theme.menu_emblem,
            self.theme.menu_emblem.get_rect(center=(SCREEN_WIDTH // 2, 188)),
        )

        # Exact 9 Mini Militia buttons (4 corner + 3 center stacked + 2 corner)
        for b in self.menu_hex_buttons:
            font_use = self.fonts["med"]
            b.draw(self.screen, font_use)

        if self.status_msg:
            st = self.fonts["small"].render(self.status_msg, True, self.status_color)
            self.screen.blit(st, st.get_rect(center=(SCREEN_WIDTH // 2, 692)))

    def _draw_pro_pack(self, time_sec: float) -> None:
        self.screen.blit(self.theme.screen_bg, (0, 0))
        self.screen.blit(self.fonts["big"].render("PRO PACK  •  ALL PERKS UNLOCKED", True, (248, 250, 255)), (56, 36))
        draw_pill(self.screen, (620, 44), "FREE EDITION", self.fonts["tiny"], (178, 108, 28), (255, 255, 255), (245, 194, 106))

        draw_panel(self.screen, (250, 118, 780, 468), "Porattam Pro Features Active", self.fonts["med"], accent_color=(218, 148, 54))
        perks = [
            "• Zero-Gravity Mode & Unlimited Jetpack Flight unlocked",
            "• Full Arsenal access: Sniper 4.0x, M4A1 2.2x, Shotgun, Rocket & SMG",
            "• Custom Tuxedo, Neon Green Hair, Goggles, Gear & Photo Avatar",
            "• PC Mouse+WASD and Mobile Dual-Stick Touch HUD supported",
        ]
        for idx, line in enumerate(perks):
            txt = self.fonts["small"].render(line, True, (236, 240, 248))
            self.screen.blit(txt, (300, 196 + idx * 44))

        for b in self.pro_pack_buttons:
            b.draw(self.screen, self.fonts["med"])

    def _draw_local_setup(self, time_sec: float) -> None:
        self.screen.blit(self.theme.screen_bg, (0, 0))
        self.screen.blit(self.fonts["big"].render("LOCAL PLAY  •  ARENA SETUP", True, COLOR_TEXT), (56, 34))
        draw_pill(self.screen, (526, 42), "OFFLINE & BOTS", self.fonts["tiny"], (28, 58, 32), COLOR_SUCCESS, COLOR_SUCCESS)

        draw_panel(self.screen, (260, 108, 760, 560), "THARAVAADU  •  Flight & AI Setup", self.fonts["med"], accent_color=COLOR_GREEN)
        mkey, mname, mdesc = MAP_LIST[self.selected_map_idx]
        draw_map_preview(self.screen, mkey, (310, 174, 660, 210))

        m_lbl = self.fonts["big"].render(mname, True, COLOR_ACCENT)
        self.screen.blit(m_lbl, m_lbl.get_rect(center=(640, 412)))
        desc = self.fonts["small"].render(mdesc, True, COLOR_TEXT_DIM)
        self.screen.blit(desc, desc.get_rect(center=(640, 442)))

        b_lbl = self.fonts["med"].render(f"{self.bot_count} Bots", True, COLOR_TEXT)
        self.screen.blit(b_lbl, b_lbl.get_rect(center=(851, 490)))

        if self.game_settings.is_mobile_active():
            hint_text = (
                "Mobile Touch Active: Left Stick = Move & Fly  •  Right Stick = Aim & Shoot  •  Thumb Arc = Scope/Melee/Nade"
            )
            hint_col = COLOR_ACCENT
        else:
            hint_text = (
                "No Gravity Active: W / Space = Thrust  •  S / Down = Descend  •  Unlimited Jetpack"
                if self.no_gravity_mode
                else "Standard Gravity: W / Space = Jump & Jetpack  •  Click GRAVITY button for Zero-G Flight"
            )
            hint_col = COLOR_ACCENT if self.no_gravity_mode else COLOR_TEXT_DIM
        hint = self.fonts["tiny"].render(hint_text, True, hint_col)
        self.screen.blit(hint, hint.get_rect(center=(640, 538)))

        for b in self.local_setup_buttons:
            font_use = self.fonts["med"] if isinstance(b, HexCombatButton) and b.label == "DEPLOY TO BATTLE" else self.fonts["small"]
            b.draw(self.screen, font_use)

    def _draw_auth(self, time_sec: float) -> None:
        self.screen.blit(self.theme.screen_bg, (0, 0))

        emblem = pygame.transform.smoothscale(
            self.theme.menu_emblem,
            (460, int(460 * self.theme.menu_emblem.get_height() / max(1, self.theme.menu_emblem.get_width()))),
        )
        ey = 270 + int(math.sin(time_sec * 1.6) * 5)
        self.screen.blit(emblem, emblem.get_rect(center=(320, ey)))
        cap = self.fonts["med"].render(f"ACTIVE CALLSIGN: {self.profile.username}", True, (218, 148, 54))
        self.screen.blit(cap, cap.get_rect(center=(320, ey + 132)))

        draw_panel(self.screen, (634, 100, 502, 504), "Account & Profile", self.fonts["med"], accent_color=COLOR_ACCENT)
        self.auth_user.draw(self.screen, self.fonts["small"], self.fonts["tiny"], time_sec)
        self.auth_pass.draw(self.screen, self.fonts["small"], self.fonts["tiny"], time_sec)
        pygame.draw.line(self.screen, (52, 64, 88), (680, 412), (1090, 412), 1)
        self.auth_guest.draw(self.screen, self.fonts["small"], self.fonts["tiny"], time_sec)

        for b in self.auth_buttons:
            b.draw(self.screen, self.fonts["small"])

        if self.status_msg:
            st = self.fonts["small"].render(self.status_msg, True, self.status_color)
            self.screen.blit(st, st.get_rect(center=(885, 636)))

    def _draw_mp_hub(self, time_sec: float) -> None:
        self.screen.blit(self.theme.screen_bg, (0, 0))
        self.screen.blit(self.fonts["big"].render("PLAY ONLINE  •  MULTIPLAYER ROOMS", True, COLOR_TEXT), (56, 36))
        draw_pill(self.screen, (648, 44), "PRIVATE ROOMS", self.fonts["tiny"], (24, 48, 82), COLOR_PRIMARY, COLOR_PRIMARY)
        self.screen.blit(self.fonts["small"].render(self.status_msg, True, self.status_color), (58, 84))

        draw_panel(self.screen, (66, 150, 480, 340), "Host or Connect to Server", self.fonts["med"], accent_color=COLOR_ACCENT)
        self.mp_server_input.draw(self.screen, self.fonts["small"], self.fonts["tiny"], time_sec)

        draw_panel(self.screen, (652, 150, 480, 340), "Join Private Room", self.fonts["med"], accent_color=COLOR_GREEN)
        self.mp_code_input.draw(self.screen, self.fonts["small"], self.fonts["tiny"], time_sec)

        for b in self.mp_hub_buttons:
            b.draw(self.screen, self.fonts["small"])

    def _draw_mp_lobby(self, time_sec: float) -> None:
        self.screen.blit(self.theme.screen_bg, (0, 0))
        lobby, _, err = self.mp_client.get_state()
        code = lobby.get("code", "------") if lobby else "------"
        map_key = lobby.get("map_key", "tharavaadu") if lobby else "tharavaadu"
        map_name = next((m[1] for m in MAP_LIST if m[0] == map_key), map_key)
        no_gravity = bool(lobby.get("no_gravity", False)) if lobby else False
        gravity_txt = "NO GRAVITY (UNLIMITED JETPACK)" if no_gravity else "NORMAL"

        self.screen.blit(self.fonts["big"].render("PRIVATE COMBAT LOBBY", True, COLOR_TEXT), (56, 34))
        draw_pill(self.screen, (470, 40), f"ROOM CODE: {code}", self.fonts["med"], (46, 34, 22), COLOR_ACCENT, COLOR_ACCENT)
        self.screen.blit(self.fonts["small"].render(f"Map: {map_name}   •   Gravity: {gravity_txt}   •   Server: {self.mp_server_input.text}", True, COLOR_TEXT), (58, 84))

        draw_panel(self.screen, (56, 136, 770, 504), "Troopers in Room", self.fonts["med"], accent_color=COLOR_PRIMARY)
        members = lobby.get("members", []) if lobby else []
        for idx, m in enumerate(members):
            ry = 208 + idx * 52
            pygame.draw.rect(self.screen, (28, 36, 52), (84, ry - 6, 712, 42), border_radius=8)
            role = "  [HOST]" if m.get("is_host") else ""
            line = self.fonts["med"].render(f"{m['name']}{role}", True, COLOR_TEXT)
            self.screen.blit(line, (104, ry))
            if m.get("ready"):
                draw_pill(self.screen, (680, ry), "READY", self.fonts["tiny"], (24, 54, 42), COLOR_SUCCESS)
            else:
                draw_pill(self.screen, (662, ry), "WAITING", self.fonts["tiny"], (48, 42, 24), COLOR_WARNING)

        draw_panel(self.screen, (852, 136, 340, 504), "Match Controls", self.fonts["med"], accent_color=COLOR_ACCENT)
        is_host = bool(lobby and lobby.get("host_id") == self.mp_client.player_id)
        for idx, b in enumerate(self.mp_lobby_buttons):
            if idx in (1, 2) and not is_host:
                continue
            b.draw(self.screen, self.fonts["small"])

        msg = err or self.status_msg
        if msg:
            self.screen.blit(self.fonts["small"].render(msg, True, COLOR_DANGER if err else COLOR_ACCENT), (56, 658))

    def _draw_leaderboard(self, time_sec: float) -> None:
        self.screen.blit(self.theme.screen_bg, (0, 0))
        self.screen.blit(self.fonts["big"].render("LEADERBOARD & MATCH HISTORY", True, COLOR_TEXT), (56, 36))
        draw_pill(self.screen, (570, 44), "HALL OF FAME", self.fonts["tiny"], (56, 34, 82), (204, 152, 255), COLOR_PURPLE)

        draw_panel(self.screen, (56, 108, 566, 496), "Top Registered Troopers", self.fonts["med"], accent_color=COLOR_ACCENT)
        rows = self.db.get_leaderboard(10)
        self.screen.blit(self.fonts["mono"].render("PLAYER              WINS   KILLS   DEATHS  BEST", True, COLOR_TEXT_DIM), (80, 174))
        for i, r in enumerate(rows):
            ry = 208 + i * 34
            if i % 2 == 0:
                pygame.draw.rect(self.screen, (26, 34, 50), (74, ry - 4, 530, 28), border_radius=6)
            txt = f"{r['username']:<18}  {r['wins']:>4}    {r['kills']:>4}     {r['deaths']:>4}   {r['best_score']:>5}"
            self.screen.blit(self.fonts["mono"].render(txt, True, COLOR_TEXT), (80, ry))

        draw_panel(self.screen, (648, 108, 576, 496), "Recent Matches", self.fonts["med"], accent_color=COLOR_PURPLE)
        history = self.db.get_recent_matches(10)
        for i, h in enumerate(history):
            ry = 176 + i * 38
            if i % 2 == 0:
                pygame.draw.rect(self.screen, (26, 34, 50), (666, ry - 4, 540, 32), border_radius=6)
            txt = f"{h['mode'][:12]:<12} | {h['map_key']:<14} | Winner: {h['winner_name'][:14]}"
            self.screen.blit(self.fonts["mono"].render(txt, True, COLOR_TEXT), (674, ry))

        self.lb_back_btn.draw(self.screen, self.fonts["small"])


def main() -> None:
    app = FaceStrikeApp()
    app.run()


if __name__ == "__main__":
    main()
