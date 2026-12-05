"""Verification tests for the THARAVAADU map, scrolling, collisions, bots, pickups, and multiplayer."""

import os
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from database.models import Database
from game.audio import SoundManager
from game.map import MAP_LIST, Camera, build_map
from game.match import LocalMatchSession, check_scope_toggle, read_local_player_input
from game.player import Player, PlayerInput
from game.powerups_3d import get_powerup_3d_renderer, reset_powerup_3d_renderer
from game.renderer import GRENADE_BTN_CENTER, MELEE_BTN_CENTER, SCOPE_BTN_CENTER, FaceSurfaceCache
from multiplayer.client import MultiplayerClient
from multiplayer.server import EmbeddedServer
from settings import JETPACK_MAX_FUEL, SCREEN_WIDTH, WEAPONS


def test_tharavaadu_is_sole_map_and_large_scale():
    assert len(MAP_LIST) == 1
    assert MAP_LIST[0][0] == "tharavaadu"
    assert MAP_LIST[0][1] == "THARAVAADU"

    tharavaadu = build_map("tharavaadu")
    assert build_map("any_other_key").key == "tharavaadu"
    assert tharavaadu.width >= 5000
    assert tharavaadu.width > SCREEN_WIDTH * 3
    assert len(tharavaadu.spawn_points) >= 10
    assert len(tharavaadu.pickups) >= 14
    assert len(tharavaadu.bridge_indices) == 0
    assert {d[0] for d in tharavaadu.decorations} <= {"coconut", "banana", "bush", "rock"}
    assert len(tharavaadu.platforms) >= 30
    assert len(tharavaadu.waterfalls) >= 2
    assert len(tharavaadu.rivers) >= 2

    # Verify old grenade pickups were removed and replaced with 3D health, 1-min jetpack, and Mini Militia guns
    kinds = {pk.kind for pk in tharavaadu.pickups}
    assert kinds == {"health", "jetpack_boost", "weapon"}
    weapon_vals = {pk.value for pk in tharavaadu.pickups if pk.kind == "weapon"}
    for expected_gun in ("pistol", "deagle", "m4", "shotgun", "sniper"):
        assert expected_gun in weapon_vals


def test_tharavaadu_movement_jetpack_collisions_and_camera_scroll():
    gmap = build_map("tharavaadu")
    cam = Camera()
    player = Player("p1", "Tester", 130, gmap.height - 150)

    def seq():
        seq.n += 1
        return seq.n

    seq.n = 0

    # Walk right, jump, and fly with jetpack across Zone 1 -> Zone 2
    for _ in range(45):
        player.update(1 / 60, PlayerInput(move_dir=1.0, jetpack=True), gmap.platforms, gmap.width, gmap.height, seq, seq)
        cam.update(player.box.centerx, player.box.centery, gmap.width, gmap.height, 1 / 60)

    assert player.box.x > 130
    assert cam.x >= 0.0

    # Verify camera scrolls horizontally into deep right side of the 5200px map
    player.spawn(4600, gmap.height - 160)
    for _ in range(60):
        cam.update(player.box.centerx, player.box.centery, gmap.width, gmap.height, 1 / 60)
    assert cam.x > 3000.0
    assert cam.x <= gmap.width - SCREEN_WIDTH

    # Verify world edge prevents falling outside boundaries
    player.spawn(gmap.width - 50, gmap.height - 150)
    for _ in range(30):
        player.update(1 / 60, PlayerInput(move_dir=1.0), gmap.platforms, gmap.width, gmap.height, seq, seq)
    assert player.box.right <= gmap.width - 32.0 + 0.5


def test_tharavaadu_local_match_bots_pickups_and_rendering(tmp_path: Path, monkeypatch):
    pygame.init()
    screen = pygame.display.set_mode((1280, 720))
    char_dir = tmp_path / "chars"
    char_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr("customization.face_crop.CHARACTERS_DIR", char_dir)

    try:
        db = Database(db_path=tmp_path / "thara.db")
        prof = db.create_guest_profile("KeralaHero")
        audio = SoundManager(enabled=False)
        cache = FaceSurfaceCache()
        fonts = {
            "small": pygame.font.SysFont("segoeui", 16),
            "med": pygame.font.SysFont("segoeui", 21, bold=True),
            "big": pygame.font.SysFont("segoeui", 32, bold=True),
        }

        match = LocalMatchSession(prof, "tharavaadu", bot_count=3, db=db, audio=audio, face_cache=cache, no_gravity=True)
        assert match.game_map.name == "THARAVAADU"
        assert match.no_gravity is True
        assert len(match.players) == 4
        reset_powerup_3d_renderer()
        assert get_powerup_3d_renderer().get_sprite("jetpack_boost", "60").get_width() > 30

        # Clicking HUD Melee or Grenade button triggers action cleanly without firing gun
        melee_ev = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=MELEE_BTN_CENTER)
        inp_m = read_local_player_input(match.human, 0.0, 0.0, [melee_ev])
        assert inp_m.melee is True and inp_m.shoot is False

        nade_ev = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=GRENADE_BTN_CENTER)
        inp_g = read_local_player_input(match.human, 0.0, 0.0, [nade_ev])
        assert inp_g.throw_grenade is True and inp_g.shoot is False

        # Clicking HUD Scope button or pressing Z toggles per-gun Mini Militia scope
        scope_ev = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=SCOPE_BTN_CENTER)
        assert check_scope_toggle([scope_ev]) is True
        assert read_local_player_input(match.human, 0.0, 0.0, [scope_ev]).shoot is False

        assert WEAPONS["sniper"]["scope_fov"] < WEAPONS["m4"]["scope_fov"] < WEAPONS["pistol"]["scope_fov"]
        assert WEAPONS["sniper"]["scope_look"] > WEAPONS["m4"]["scope_look"] > WEAPONS["pistol"]["scope_look"]

        match.human.equip_weapon("pistol")
        match.update(1 / 60, [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_z)])
        assert match.scope_active is True
        for _ in range(45):
            match.update(1 / 60, [])
        pistol_zoom = match.camera.zoom
        pistol_vw, _ = match.camera.world_view_size()

        match.human.equip_weapon("sniper")
        for _ in range(45):
            match.update(1 / 60, [])
        sniper_zoom = match.camera.zoom
        sniper_vw, _ = match.camera.world_view_size()
        assert sniper_zoom < pistol_zoom
        assert sniper_vw > pistol_vw
        match.draw(screen, fonts, 1.0)

        for i in range(15):
            match.update(1 / 60, [])
            match.draw(screen, fonts, i * (1 / 60))

        # Verify unlimited jetpack & descend in no-gravity mode on Player directly
        match.human.spawn(400, 600)
        for _ in range(60):
            match.human.update(
                1 / 60,
                PlayerInput(jetpack=True),
                match.game_map.platforms,
                match.game_map.width,
                match.game_map.height,
                lambda: 999,
                lambda: 999,
                no_gravity=True,
                unlimited_jetpack=True,
            )
        assert match.human.jetpack.fuel == JETPACK_MAX_FUEL
        assert match.human.box.y < 600.0
    finally:
        pygame.quit()


def test_tharavaadu_multiplayer_compatibility():
    srv = EmbeddedServer(host="127.0.0.1", port=0)
    port = srv.start()
    c1 = MultiplayerClient()
    c2 = MultiplayerClient()
    try:
        assert c1.connect(f"ws://127.0.0.1:{port}")[0]
        assert c2.connect(f"ws://127.0.0.1:{port}")[0]
        deadline = time.time() + 2.0
        while (c1.player_id is None or c2.player_id is None) and time.time() < deadline:
            time.sleep(0.02)

        c1.create_room("HostPlayer", (86, 128, 78), (120, 132, 148), "tharavaadu", no_gravity=True)
        deadline = time.time() + 2.0
        lobby = None
        while time.time() < deadline:
            lobby, _, _ = c1.get_state()
            if lobby:
                break
            time.sleep(0.02)
        assert lobby is not None and lobby["map_key"] == "tharavaadu" and lobby["no_gravity"] is True

        c2.join_room(lobby["code"], "JoinPlayer", (56, 118, 204), (232, 118, 34))
        deadline = time.time() + 2.0
        while time.time() < deadline:
            l2, _, _ = c2.get_state()
            if l2 and len(l2.get("members", [])) == 2:
                break
            time.sleep(0.02)

        c1.start_match()
        deadline = time.time() + 2.0
        snap = None
        while time.time() < deadline:
            _, snap, _ = c2.get_state()
            if snap and snap.get("state") == "playing":
                break
            time.sleep(0.02)
        assert snap is not None and snap["map_key"] == "tharavaadu"
        assert snap["no_gravity"] is True
        assert len(snap["players"]) == 2
    finally:
        c1.disconnect()
        c2.disconnect()
        srv.stop()
