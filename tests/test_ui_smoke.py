"""Headless Pygame smoke test covering intro fade, tap-to-start, Porattam UI, and match tick."""

import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
from PIL import Image

from game.character_3d import reset_character_3d_rig
from game.logo import generate_poorattam_logo_png
from game.powerups_3d import reset_powerup_3d_renderer
from game.tharavaadu_art import reset_tharavaadu_renderer
from game.touch_controls import MobileTouchController
from game.user_settings import GameSettings
from main import FaceStrikeApp
from settings import SCREEN_HEIGHT, SCREEN_WIDTH


def test_poorattam_logo_generation(tmp_path: Path):
    out = generate_poorattam_logo_png(tmp_path / "logo.png")
    assert out.exists()
    with Image.open(out) as img:
        assert img.size == (600, 190)
        assert img.mode == "RGBA"


def test_headless_app_screens_and_match_tick(tmp_path: Path, monkeypatch):
    char_dir = tmp_path / "chars"
    char_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr("settings.DB_PATH", tmp_path / "smoke.db")
    monkeypatch.setattr("customization.face_crop.CHARACTERS_DIR", char_dir)
    monkeypatch.setattr("customization.character_editor.CHARACTERS_DIR", char_dir)
    monkeypatch.setattr("customization.avatar_builder.CHARACTERS_DIR", char_dir)
    reset_tharavaadu_renderer()
    reset_character_3d_rig()
    reset_powerup_3d_renderer()
    app = FaceStrikeApp()
    try:
        app.db = type(app.db)(db_path=tmp_path / "smoke.db")

        # 1. Intro PUBG-style left-to-right 'MADE BY NOBODY' fade-in / hold / fade-out -> directly transitions to menu (no tap_start)
        assert app.state == "intro"
        app._update(0.45, [])
        assert app.intro.alpha > 0
        app._draw(0.45)
        # During left-to-right fade-in, left portion has higher alpha than far right edge
        assert app.intro._work_surf is not None
        wa = pygame.surfarray.array_alpha(app.intro._work_surf)
        assert int(wa[: wa.shape[0] // 3, :].max()) > int(wa[-wa.shape[0] // 5 :, :].max())
        app._update(3.2, [])
        assert app.state == "menu"

        # 2. Porattam Home Menu UI (Store & Friends removed, Avatar bottom-right, Orange Quick Play & Green buttons)
        expected_labels = [
            "PRO PACK",
            "LOGIN",
            "QUICK PLAY",
            "PLAY ONLINE",
            "PRACTICE (LOCAL)",
            "SETTINGS",
            "AVATAR",
        ]
        assert [b.label for b in app.menu_hex_buttons] == expected_labels
        by_lbl = {b.label: b for b in app.menu_hex_buttons}
        assert by_lbl["QUICK PLAY"].scheme == "orange"
        for green_lbl in ("PRO PACK", "LOGIN", "PLAY ONLINE", "PRACTICE (LOCAL)", "SETTINGS", "AVATAR"):
            assert by_lbl[green_lbl].scheme == "green"
        assert by_lbl["AVATAR"].rect.x >= 1000 and by_lbl["AVATAR"].rect.y >= 550
        app._draw(3.8)
        app._set_state("pro_pack")
        app._draw(3.82)
        app._set_state("menu")

        # 2b. Functional Settings & Controls screen
        app._open_settings()
        assert app.state == "settings" and app.settings_screen is not None
        app.settings_screen._toggle_mute()
        assert app.audio.muted is True
        app.settings_screen._toggle_mute()
        app.settings_screen._toggle_gravity()
        app.settings_screen._cycle_time()
        scope_row_rect = next(r for attr, _, _, r in app.settings_screen.key_rows if attr == "key_scope")
        app.settings_screen.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=scope_row_rect.center))
        app.settings_screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_x))
        assert app.game_settings.key_scope == pygame.K_x
        app.settings_screen._cycle_input_mode()
        assert app.game_settings.input_mode == "pc"
        app.settings_screen._cycle_input_mode()
        assert app.game_settings.input_mode == "mobile"
        assert app.game_settings.is_mobile_active() is True
        app._draw(3.85)
        app.settings_screen._reset_all()
        app.settings_screen._close()
        assert app.state == "menu"

        # 3. Local Play setup, No Gravity toggle & Auth screens
        app._open_local_setup()
        assert app.state == "local_setup"
        app._toggle_no_gravity()
        assert app.no_gravity_mode is True
        app._draw(3.9)
        app._set_state("auth")
        app._draw(4.0)
        app.auth_guest.text = "SmokeHero"
        app._do_guest()
        assert app.state == "menu"

        # 4. Mini Militia Avatar Studio -> cycle 5 tabs + Preset + Save
        app._open_editor()
        assert app.editor is not None
        for t_idx in range(5):
            app.editor.active_tab = t_idx
            app.editor.draw(app.screen, app.fonts, 0.3)
        app.editor._on_preset()
        app.editor.draw(app.screen, app.fonts, 0.35)
        app.editor._on_save()
        app._update(1 / 60, [])
        assert app.state == "menu"

        # 5. Local Match with bots -> step & render in PC mode and Mobile Dual-Stick mode
        app._start_local_match()
        assert app.state == "local_match" and app.local_match is not None
        for i in range(10):
            app._update(1 / 60, [])
            app._draw(0.4 + i * (1 / 60))

        # Verify Mobile auto-detection on FINGERDOWN and dual-stick rendering cleanly
        touch_ev = pygame.event.Event(
            pygame.FINGERDOWN,
            finger_id=1,
            x=146 / SCREEN_WIDTH,
            y=(SCREEN_HEIGHT - 134) / SCREEN_HEIGHT,
        )
        app._update(1 / 60, [touch_ev])
        assert app.game_settings.is_mobile_active() is True
        app._draw(0.58)

        # Verify ESC triggers "Are you sure you want to leave from match?" YES/NO confirmation
        app._update(1 / 60, [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)])
        assert app.local_match.leave_confirm.active is True
        assert app.local_match.aborted is False
        app._draw(0.6)
        # Clicking NO resumes playing without leaving
        no_pos = app.local_match.leave_confirm.no_btn.rect.center
        app._update(1 / 60, [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=no_pos)])
        assert app.local_match.leave_confirm.active is False
        assert app.local_match.aborted is False
        # Pressing ESC again and clicking YES aborts cleanly to menu
        app._update(1 / 60, [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)])
        assert app.local_match.leave_confirm.active is True
        yes_pos = app.local_match.leave_confirm.yes_btn.rect.center
        app._update(1 / 60, [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=yes_pos)])
        assert app.state == "menu"

        # 6. Leaderboard & MP Hub render
        app._open_leaderboard()
        app._draw(0.6)
        app._open_mp_hub()
        app._draw(0.7)
    finally:
        app.mp_client.disconnect()
        if app.embedded_server is not None:
            app.embedded_server.stop()
        pygame.quit()


def test_mobile_dual_stick_multitouch_and_device_mode(monkeypatch):
    cfg = GameSettings()
    assert cfg.is_mobile_active() is False
    monkeypatch.setenv("PORATTAM_MOBILE", "1")
    assert cfg.is_mobile_active() is True
    monkeypatch.delenv("PORATTAM_MOBILE", raising=False)
    cfg.input_mode = "pc"
    assert cfg.is_mobile_active() is False
    cfg.input_mode = "mobile"
    assert cfg.is_mobile_active() is True

    touch = MobileTouchController()
    lx, ly = touch.move_stick.home
    rx, ry = touch.aim_stick.home
    # Two fingers simultaneously: finger 1 pushes Move Stick up-right, finger 2 pushes Aim/Fire Stick right
    ev_left_down = pygame.event.Event(pygame.FINGERDOWN, finger_id=11, x=lx / SCREEN_WIDTH, y=ly / SCREEN_HEIGHT)
    ev_left_drag = pygame.event.Event(pygame.FINGERMOTION, finger_id=11, x=(lx + 55) / SCREEN_WIDTH, y=(ly - 60) / SCREEN_HEIGHT)
    ev_right_down = pygame.event.Event(pygame.FINGERDOWN, finger_id=22, x=(rx + 68) / SCREEN_WIDTH, y=ry / SCREEN_HEIGHT)
    touch.process_events([ev_left_down, ev_left_drag, ev_right_down])
    inp = touch.build_input(None)
    assert inp.move_dir > 0.5
    assert inp.jetpack is True
    assert inp.shoot is True

    # Thumb melee & scope tap checks
    mx, my = touch.action_buttons["melee"][0]
    touch.process_events([pygame.event.Event(pygame.FINGERDOWN, finger_id=33, x=mx / SCREEN_WIDTH, y=my / SCREEN_HEIGHT)])
    assert touch.build_input(None).melee is True

    sx, sy = touch.action_buttons["scope"][0]
    assert touch.process_events([pygame.event.Event(pygame.FINGERDOWN, finger_id=44, x=sx / SCREEN_WIDTH, y=sy / SCREEN_HEIGHT)]) is True
