"""Local Deathmatch arena simulation and Multiplayer match client view."""

import math
import random
from typing import Dict, List, Optional, Tuple

import pygame

from customization.face_crop import generate_stylized_face_png
from database.models import Database, PlayerProfile
from game.audio import SoundManager
from game.bullet import Bullet, Grenade, Particle
from game.collision import segment_intersects_rect
from game.enemy import BotAI
from game.map import Camera, GameMap, build_map
from game.player import Player, PlayerInput, apply_pickup_to_player, resolve_melee_targets
from game.renderer import (
    GRENADE_BTN_CENTER,
    HUD_ACTION_RADIUS,
    MELEE_BTN_CENTER,
    SCOPE_BTN_CENTER,
    FaceSurfaceCache,
    draw_bullets_and_effects,
    draw_hud,
    draw_map_background,
    draw_pickups,
    draw_player_character,
    draw_scope_laser,
    draw_scope_overlay,
)
from game.porattam_theme import HexCombatButton
from game.ui import Button, draw_panel
from game.touch_controls import MobileTouchController, TOP_WEAPON_CARD_RECT
from game.user_settings import GameSettings, format_key_name
from multiplayer.client import MultiplayerClient
from settings import (
    COLOR_ACCENT,
    COLOR_BG,
    COLOR_PRIMARY,
    COLOR_SUCCESS,
    COLOR_TEXT,
    COLOR_TEXT_DIM,
    DEFAULT_KILL_LIMIT,
    DEFAULT_MATCH_TIME,
    JETPACK_PALETTE,
    MAX_GRENADES,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SUIT_PALETTE,
)


BOT_NAMES = ["Viper", "Nova", "Rook", "Blaze", "Ghost", "Titan"]


def _camera_scope_params(player: Optional[Player], scope_active: bool) -> Tuple[float, float]:
    """Return (look_ahead, target_zoom) tailored to the equipped gun's scope."""
    if not scope_active or player is None or not player.alive:
        return (0.0, 1.0)
    spec = player.current_weapon.spec
    return (float(spec.get("scope_look", 220.0)), float(spec.get("scope_fov", 0.82)))


def check_scope_toggle(
    events: List[pygame.event.Event],
    game_settings: Optional[GameSettings] = None,
) -> bool:
    """Return True if user pressed Scope key, C, middle-clicked, or clicked the HUD Scope button."""
    scope_k = game_settings.key_scope if game_settings else pygame.K_z
    for ev in events:
        if ev.type == pygame.KEYDOWN and ev.key in (scope_k, pygame.K_c):
            return True
        if ev.type == pygame.MOUSEBUTTONDOWN:
            if ev.button == 2:
                return True
            if ev.button == 1:
                ex, ey = ev.pos
                if math.hypot(ex - SCOPE_BTN_CENTER[0], ey - SCOPE_BTN_CENTER[1]) <= HUD_ACTION_RADIUS:
                    return True
    return False


def _update_scope_state(
    events: List[pygame.event.Event],
    current_active: bool,
    alive: bool,
    game_settings: GameSettings,
    audio: SoundManager,
) -> bool:
    if not alive:
        return False
    if game_settings.scope_hold:
        keys = pygame.key.get_pressed()
        m_btns = pygame.mouse.get_pressed()
        mx, my = pygame.mouse.get_pos()
        hold_hud = m_btns[0] and math.hypot(mx - SCOPE_BTN_CENTER[0], my - SCOPE_BTN_CENTER[1]) <= HUD_ACTION_RADIUS
        return bool(keys[game_settings.key_scope] or keys[pygame.K_c] or m_btns[1] or hold_hud)
    if check_scope_toggle(events, game_settings):
        audio.play("ui", 0.35)
        return not current_active
    return current_active


def _hud_key_labels(game_settings: GameSettings) -> Dict[str, str]:
    return {
        "scope": format_key_name(game_settings.key_scope)[:3],
        "melee": format_key_name(game_settings.key_melee)[:3],
        "grenade": format_key_name(game_settings.key_grenade)[:3],
        "swap": format_key_name(game_settings.key_swap)[:3],
    }


def _render_world_view(
    screen: pygame.Surface,
    camera: Camera,
    game_map: GameMap,
    players: List[Player],
    bullets: List[Bullet],
    grenades: List[Grenade],
    particles: List[Particle],
    local_player: Optional[Player],
    scope_active: bool,
    time_sec: float,
    fonts: Dict[str, pygame.font.Font],
    face_lookup: callable,
    cached_buf: Optional[pygame.Surface],
    scope_key_label: str = "Z",
    show_aim_laser: bool = False,
) -> Optional[pygame.Surface]:
    """Render arena onto native screen or zoomed-out scope buffer, then smoothscale to screen."""
    cam_x, cam_y = camera.offset()
    if camera.zoom >= 0.995:
        target = screen
    else:
        vw, vh = camera.world_view_size()
        if cached_buf is None or cached_buf.get_size() != (vw, vh):
            cached_buf = pygame.Surface((vw, vh))
        target = cached_buf

    draw_map_background(target, game_map, cam_x, cam_y, time_sec)
    draw_pickups(target, game_map.pickups, cam_x, cam_y, time_sec, fonts["small"])

    if (scope_active or show_aim_laser) and local_player is not None and local_player.alive:
        draw_scope_laser(target, local_player, game_map, cam_x, cam_y)

    for p in players:
        is_local = local_player is not None and p.id == local_player.id
        draw_player_character(target, p, cam_x, cam_y, face_lookup(p, is_local), fonts["small"], is_local=is_local, time_sec=time_sec)

    draw_bullets_and_effects(target, bullets, grenades, particles, cam_x, cam_y)

    if target is not screen:
        pygame.transform.smoothscale(target, (SCREEN_WIDTH, SCREEN_HEIGHT), screen)

    if scope_active and local_player is not None and local_player.alive:
        draw_scope_overlay(screen, local_player, fonts, scope_key_label=scope_key_label)

    return cached_buf


def read_local_player_input(
    player: Optional[Player],
    cam_x: float,
    cam_y: float,
    events: List[pygame.event.Event],
    zoom: float = 1.0,
    game_settings: Optional[GameSettings] = None,
) -> PlayerInput:
    """Poll keyboard and mouse state to build a normalized PlayerInput."""
    cfg = game_settings or GameSettings()
    keys = pygame.key.get_pressed()
    mouse_buttons = pygame.mouse.get_pressed()
    mx, my = pygame.mouse.get_pos()

    move_dir = 0.0
    if keys[cfg.key_left] or keys[pygame.K_LEFT]:
        move_dir -= 1.0
    if keys[cfg.key_right] or keys[pygame.K_RIGHT]:
        move_dir += 1.0

    jump_key = bool(keys[cfg.key_up] or keys[pygame.K_UP] or keys[pygame.K_SPACE])
    jetpack_key = bool(jump_key or mouse_buttons[2] or keys[pygame.K_LSHIFT])
    descend_key = bool(keys[cfg.key_down] or keys[pygame.K_DOWN])

    aim_angle = 0.0
    if player is not None:
        gx, gy = player.gun_pivot
        inv_z = 1.0 / max(0.50, zoom)
        world_mx = mx * inv_z + cam_x
        world_my = my * inv_z + cam_y
        aim_angle = math.atan2(world_my - gy, world_mx - gx)

    switch_slot: Optional[int] = None
    scope_clicked = False
    melee_clicked = False
    grenade_clicked = False
    over_scope = math.hypot(mx - SCOPE_BTN_CENTER[0], my - SCOPE_BTN_CENTER[1]) <= HUD_ACTION_RADIUS
    over_melee = math.hypot(mx - MELEE_BTN_CENTER[0], my - MELEE_BTN_CENTER[1]) <= HUD_ACTION_RADIUS
    over_grenade = math.hypot(mx - GRENADE_BTN_CENTER[0], my - GRENADE_BTN_CENTER[1]) <= HUD_ACTION_RADIUS

    over_weapon_card = TOP_WEAPON_CARD_RECT.collidepoint(mx, my)

    for ev in events:
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_1:
                switch_slot = 0
            elif ev.key == pygame.K_2:
                switch_slot = 1
            elif ev.key == cfg.key_swap and player is not None:
                switch_slot = 1 - player.active_slot
        elif ev.type == pygame.MOUSEWHEEL and player is not None:
            switch_slot = 1 - player.active_slot
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            ex, ey = ev.pos
            if TOP_WEAPON_CARD_RECT.collidepoint(ex, ey) and player is not None:
                switch_slot = 1 - player.active_slot
            elif math.hypot(ex - SCOPE_BTN_CENTER[0], ey - SCOPE_BTN_CENTER[1]) <= HUD_ACTION_RADIUS:
                scope_clicked = True
            elif math.hypot(ex - MELEE_BTN_CENTER[0], ey - MELEE_BTN_CENTER[1]) <= HUD_ACTION_RADIUS:
                melee_clicked = True
            elif math.hypot(ex - GRENADE_BTN_CENTER[0], ey - GRENADE_BTN_CENTER[1]) <= HUD_ACTION_RADIUS:
                grenade_clicked = True

    return PlayerInput(
        move_dir=move_dir,
        jump=jump_key,
        jetpack=jetpack_key,
        descend=descend_key,
        aim_angle=aim_angle,
        shoot=bool(mouse_buttons[0]) and not (over_weapon_card or over_scope or over_melee or over_grenade or scope_clicked or melee_clicked or grenade_clicked),
        reload=bool(keys[cfg.key_reload]),
        throw_grenade=bool(keys[cfg.key_grenade] or keys[pygame.K_e] or grenade_clicked),
        melee=bool(keys[cfg.key_melee] or keys[pygame.K_v] or melee_clicked),
        switch_weapon=switch_slot,
    )


class LeaveMatchConfirmDialog:
    """In-match confirmation overlay shown when pressing ESC while playing."""

    def __init__(self, on_confirm_leave, game_settings: GameSettings) -> None:
        self.active = False
        self.on_confirm_leave = on_confirm_leave
        self.game_settings = game_settings
        cx, cy = SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2
        self.panel_rect = pygame.Rect(cx - 250, cy - 110, 500, 220)
        self.yes_btn = HexCombatButton((cx - 196, cy + 28, 178, 56), "YES", self._yes, scheme="orange", shape="corner")
        self.no_btn = HexCombatButton((cx + 18, cy + 28, 178, 56), "NO", self.close, scheme="green", shape="corner")

    def open(self) -> None:
        self.active = True
        pygame.mouse.set_visible(True)

    def close(self) -> None:
        self.active = False
        if not self.game_settings.is_mobile_active():
            pygame.mouse.set_visible(False)

    def _yes(self) -> None:
        self.active = False
        pygame.mouse.set_visible(True)
        self.on_confirm_leave()

    def handle_events(self, events: List[pygame.event.Event]) -> bool:
        """Process ESC toggle or YES/NO clicks; return True if dialog is active."""
        if not self.active:
            for ev in events:
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    self.open()
                    return True
            return False

        for ev in events:
            if ev.type == pygame.FINGERDOWN:
                ev = pygame.event.Event(
                    pygame.MOUSEBUTTONDOWN,
                    button=1,
                    pos=(int(ev.x * SCREEN_WIDTH), int(ev.y * SCREEN_HEIGHT)),
                )
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE or ev.key == pygame.K_n:
                    self.close()
                    return True
                if ev.key in (pygame.K_RETURN, pygame.K_y):
                    self._yes()
                    return True
            self.yes_btn.handle_event(ev)
            self.no_btn.handle_event(ev)
        return True

    def draw(self, surface: pygame.Surface, fonts: Dict[str, pygame.font.Font]) -> None:
        if not self.active:
            return
        dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill((6, 5, 14, 180))
        surface.blit(dim, (0, 0))
        r = self.panel_rect
        draw_panel(surface, (r.x, r.y, r.w, r.h), "LEAVE MATCH?", fonts["med"], accent_color=(246, 130, 28))
        prompt = fonts["small"].render("Are you sure you want to leave from match?", True, COLOR_TEXT)
        surface.blit(prompt, prompt.get_rect(center=(r.centerx, r.y + 94)))
        self.yes_btn.draw(surface, fonts["med"])
        self.no_btn.draw(surface, fonts["med"])


class LocalMatchSession:
    """Runs a full local Deathmatch with custom player character + AI bots."""

    def __init__(
        self,
        profile: PlayerProfile,
        map_key: str,
        bot_count: int,
        db: Database,
        audio: SoundManager,
        face_cache: FaceSurfaceCache,
        no_gravity: bool = False,
        game_settings: Optional[GameSettings] = None,
    ) -> None:
        self.profile = profile
        self.db = db
        self.audio = audio
        self.face_cache = face_cache
        self.no_gravity = no_gravity
        self.game_settings = game_settings or GameSettings()

        self.game_map: GameMap = build_map(map_key)
        self.camera = Camera()
        self.time_remaining = float(self.game_settings.match_time)
        self.kill_limit = self.game_settings.kill_limit
        self.finished = False
        self.aborted = False
        self.recorded_stats = False
        self.winner_name = ""

        self._bullet_seq = 1
        self._grenade_seq = 1
        self.bullets: List[Bullet] = []
        self.grenades: List[Grenade] = []
        self.particles: List[Particle] = []
        self.kill_feed: List[Tuple[str, float]] = []

        spawns = list(self.game_map.spawn_points)
        random.shuffle(spawns)

        hx, hy = spawns[0]
        self.human = Player(
            player_id="local_human",
            name=profile.username,
            x=hx,
            y=hy,
            suit_color=profile.suit_color,
            jetpack_color=profile.jetpack_color,
            face_path=profile.face_path,
            is_bot=False,
        )
        self.players: List[Player] = [self.human]
        self.bots: Dict[str, BotAI] = {}

        for i in range(max(1, min(6, bot_count))):
            bx, by = spawns[(i + 1) % len(spawns)]
            bname = BOT_NAMES[i % len(BOT_NAMES)]
            suit = SUIT_PALETTE[(i + 1) % len(SUIT_PALETTE)][1]
            jet = JETPACK_PALETTE[(i + 1) % len(JETPACK_PALETTE)][1]
            preset_face = generate_stylized_face_png(
                dest_name=f"bot_{bname.lower()}",
                skin_rgb=(215 - i * 12, 175 - i * 10, 145 - i * 8),
                visor_rgb=suit,
            )
            bot = Player(
                player_id=f"bot_{i}",
                name=f"[BOT] {bname}",
                x=bx,
                y=by,
                suit_color=suit,
                jetpack_color=jet,
                face_path=str(preset_face),
                is_bot=True,
            )
            self.players.append(bot)
            base_diff = self.game_settings.difficulty_value
            self.bots[bot.id] = BotAI(bot.id, difficulty=min(1.0, base_diff + (i % 3) * 0.05))

        self.camera.x = max(0.0, self.human.box.centerx - SCREEN_WIDTH * 0.5)
        self.camera.y = max(0.0, self.human.box.centery - SCREEN_HEIGHT * 0.5)
        self.scope_active = False
        self._world_buf: Optional[pygame.Surface] = None
        self.touch = MobileTouchController()
        self.leave_confirm = LeaveMatchConfirmDialog(self._exit_match, self.game_settings)
        self.done_btn = Button((SCREEN_WIDTH // 2 - 110, 560, 220, 48), "Return to Menu", self._exit_match, accent=True)

    def _exit_match(self) -> None:
        self.aborted = True

    def _next_bullet_id(self) -> int:
        val = self._bullet_seq
        self._bullet_seq += 1
        return val

    def _next_grenade_id(self) -> int:
        val = self._grenade_seq
        self._grenade_seq += 1
        return val

    def update(self, dt: float, events: List[pygame.event.Event]) -> None:
        if self.finished:
            for ev in events:
                self.done_btn.handle_event(ev)
                if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_ESCAPE, pygame.K_RETURN):
                    self.aborted = True
            return

        if self.leave_confirm.handle_events(events):
            return

        if any(ev.type == pygame.FINGERDOWN for ev in events):
            self.game_settings.touch_detected = True

        mobile_active = self.game_settings.is_mobile_active()
        if mobile_active:
            if self.touch.process_events(events) and self.human.alive:
                self.scope_active = not self.scope_active
                self.audio.play("ui", 0.35)
            if not self.human.alive:
                self.scope_active = False
                self.touch.reset()
            human_inp = self.touch.build_input(self.human, no_gravity=self.no_gravity)
        else:
            self.scope_active = _update_scope_state(events, self.scope_active, self.human.alive, self.game_settings, self.audio)
            cam_x, cam_y = self.camera.offset()
            human_inp = read_local_player_input(self.human, cam_x, cam_y, events, zoom=self.camera.zoom, game_settings=self.game_settings)

        self.time_remaining = max(0.0, self.time_remaining - dt)
        self.game_map.update_pickups(dt)

        for p in self.players:
            was_alive = p.alive
            inp = (
                human_inp
                if p.id == self.human.id
                else self.bots[p.id].decide(p, self.players, self.game_map, dt, no_gravity=self.no_gravity)
            )
            new_bullets, new_grenade, p_events = p.update(
                dt=dt,
                inp=inp,
                platforms=self.game_map.platforms,
                world_w=self.game_map.width,
                world_h=self.game_map.height,
                next_bullet_id=self._next_bullet_id,
                next_grenade_id=self._next_grenade_id,
                no_gravity=self.no_gravity,
                unlimited_jetpack=self.no_gravity,
            )
            self.bullets.extend(new_bullets)
            if new_grenade is not None:
                self.grenades.append(new_grenade)

            for pev in p_events:
                if p.id == self.human.id or math.hypot(p.box.centerx - self.human.box.centerx, p.box.centery - self.human.box.centery) < 750:
                    if pev.startswith("shoot:"):
                        self.audio.play(pev, 0.55 if p.id == self.human.id else 0.25)
                    elif pev == "jump":
                        self.audio.play("jump", 0.4 if p.id == self.human.id else 0.18)
                    elif pev == "melee":
                        self.audio.play("melee", 0.55 if p.id == self.human.id else 0.28)
                    elif pev == "grenade":
                        self.audio.play("throw", 0.45 if p.id == self.human.id else 0.20)
                    elif pev == "reload_done":
                        if p.id == self.human.id:
                            self.audio.play("reload", 0.5)

                if pev == "melee":
                    for hit_target, killed in resolve_melee_targets(p, self.players):
                        self._spawn_sparks(hit_target.box.centerx, hit_target.box.centery, (255, 220, 120), count=10)
                        if p.id == self.human.id:
                            self.audio.play("hit", 0.55)
                        if killed:
                            self._on_kill(p, hit_target, "melee")

            if p.alive and p.jetpack.is_thrusting and random.random() < 0.65:
                self.particles.append(
                    Particle(
                        x=p.box.centerx - p.facing * 13 + random.uniform(-2, 2),
                        y=p.box.y + 40,
                        vx=random.uniform(-35, 35),
                        vy=random.uniform(90, 170),
                        life=0.22,
                        max_life=0.22,
                        size=4.5,
                        color=random.choice(
                            [(80, 235, 255), (190, 252, 255), (255, 210, 90)]
                            if p.unlimited_jetpack_timer > 0.0
                            else [(255, 160, 50), (255, 225, 110), (220, 90, 40)]
                        ),
                    )
                )

            if (not was_alive) and (not p.alive) and p.respawn_timer <= 0.0:
                sx, sy = self._choose_safe_spawn(p.id)
                p.spawn(sx, sy)

            if p.alive:
                for pk in self.game_map.pickups:
                    if pk.active and p.box.colliderect(pk.box()):
                        if apply_pickup_to_player(p, pk):
                            pk.cooldown = pk.respawn_time
                            if p.id == self.human.id:
                                self.audio.play("pickup", 0.6)

        # Bullets & Hits
        for b in self.bullets:
            if not b.alive:
                continue
            prev = (b.x, b.y)
            wall_hit = b.update(dt, self.game_map.platforms, self.game_map.width, self.game_map.height)
            end = (b.x, b.y)
            hit_player = False
            for target in self.players:
                if target.id == b.owner_id or not target.alive:
                    continue
                hit_pt = segment_intersects_rect(prev, end, target.box)
                if hit_pt is not None:
                    b.alive = False
                    hit_player = True
                    killed = target.take_damage(b.damage)
                    attacker = next((pl for pl in self.players if pl.id == b.owner_id), None)
                    if attacker:
                        attacker.damage_dealt += b.damage
                    self._spawn_sparks(hit_pt[0], hit_pt[1], (255, 95, 95), count=6)
                    if attacker and attacker.id == self.human.id:
                        self.audio.play("hit", 0.45)
                    if killed:
                        self._on_kill(attacker, target, b.weapon_key)
                    break
            if not hit_player and wall_hit is not None:
                self._spawn_sparks(wall_hit[0], wall_hit[1], b.color, count=4)

        self.bullets = [b for b in self.bullets if b.alive]

        # Grenades
        for g in self.grenades:
            if g.update(dt, self.game_map.platforms, self.game_map.width, self.game_map.height):
                self._explode_grenade(g)
        self.grenades = [g for g in self.grenades if g.alive]

        # Particles & Kill feed TTL
        self.particles = [pt for pt in self.particles if pt.update(dt)]
        self.kill_feed = [(msg, ttl - dt) for msg, ttl in self.kill_feed if ttl - dt > 0.0]

        look_ahead, target_zoom = _camera_scope_params(self.human, self.scope_active)
        self.camera.update(
            self.human.box.centerx,
            self.human.box.centery,
            self.game_map.width,
            self.game_map.height,
            dt,
            aim_angle=self.human.aim_angle,
            look_ahead=look_ahead,
            target_zoom=target_zoom,
        )

        top = max(self.players, key=lambda p: (p.kills, -p.deaths, p.score))
        if self.time_remaining <= 0.0 or top.kills >= self.kill_limit:
            self.finished = True
            self.winner_name = top.name
            if not self.recorded_stats:
                self.recorded_stats = True
                self.db.record_match(
                    profile=self.profile,
                    map_key=self.game_map.key,
                    mode="Local Deathmatch",
                    winner_name=self.winner_name,
                    kills=self.human.kills,
                    deaths=self.human.deaths,
                    score=self.human.score,
                    won=(top.id == self.human.id),
                )

    def _spawn_sparks(self, x: float, y: float, color: Tuple[int, int, int], count: int = 6) -> None:
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(60, 220)
            self.particles.append(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd,
                    life=0.25,
                    max_life=0.25,
                    size=3.5,
                    color=color,
                    gravity_scale=0.4,
                )
            )

    def _explode_grenade(self, g: Grenade) -> None:
        self.audio.play("explosion", 0.8)
        self.camera.trigger_shake(10.0, 0.25)
        self._spawn_sparks(g.x, g.y, (255, 165, 50), count=22)
        self._spawn_sparks(g.x, g.y, (255, 235, 130), count=12)
        attacker = next((pl for pl in self.players if pl.id == g.owner_id), None)
        for target in self.players:
            if not target.alive:
                continue
            dist = math.hypot(target.box.centerx - g.x, target.box.centery - g.y)
            if dist <= g.radius:
                falloff = max(0.25, 1.0 - (dist / g.radius) * 0.75)
                dmg = int(g.damage * falloff)
                if target.id == g.owner_id:
                    dmg = int(dmg * 0.5)
                killed = target.take_damage(dmg)
                if attacker and target.id != attacker.id:
                    attacker.damage_dealt += dmg
                if killed:
                    self._on_kill(attacker if target.id != g.owner_id else None, target, "grenade")

    def _on_kill(self, attacker: Optional[Player], victim: Player, weapon_key: str) -> None:
        if attacker is not None:
            attacker.kills += 1
            attacker.score += 100
            attacker.grenades = min(MAX_GRENADES, attacker.grenades + 1)
            self.kill_feed.append((f"{attacker.name} eliminated {victim.name} ({weapon_key})", 4.5))
            if attacker.id == self.human.id:
                self.audio.play("kill", 0.7)
        else:
            self.kill_feed.append((f"{victim.name} self-destructed", 4.5))
        self._spawn_sparks(victim.box.centerx, victim.box.centery, (255, 90, 90), count=16)

    def _choose_safe_spawn(self, player_id: str) -> Tuple[float, float]:
        best = self.game_map.spawn_points[0]
        best_d = -1.0
        for sx, sy in self.game_map.spawn_points:
            min_d = float("inf")
            for other in self.players:
                if other.id == player_id or not other.alive:
                    continue
                min_d = min(min_d, math.hypot(other.box.centerx - sx, other.box.centery - sy))
            if min_d > best_d:
                best_d = min_d
                best = (sx, sy)
        return best

    def draw(self, surface: pygame.Surface, fonts: Dict[str, pygame.font.Font], time_sec: float) -> None:
        labels = _hud_key_labels(self.game_settings)
        mobile_active = self.game_settings.is_mobile_active()
        show_aim_laser = mobile_active and self.touch.aim_stick.active and self.touch.aim_stick.norm >= 0.14
        self._world_buf = _render_world_view(
            screen=surface,
            camera=self.camera,
            game_map=self.game_map,
            players=self.players,
            bullets=self.bullets,
            grenades=self.grenades,
            particles=self.particles,
            local_player=self.human,
            scope_active=self.scope_active,
            time_sec=time_sec,
            fonts=fonts,
            face_lookup=lambda p, _is_local: self.face_cache.get_from_path(p.face_path, 28),
            cached_buf=self._world_buf,
            scope_key_label=labels["scope"],
            show_aim_laser=show_aim_laser,
        )

        show_tab = bool(pygame.key.get_pressed()[pygame.K_TAB])
        draw_hud(
            surface=surface,
            local_player=self.human,
            time_remaining=self.time_remaining,
            players=self.players,
            kill_feed=[m for m, _ in self.kill_feed],
            fonts=fonts,
            show_scoreboard=show_tab,
            no_gravity=self.no_gravity,
            scope_active=self.scope_active,
            key_labels=labels,
            mobile_mode=mobile_active,
        )
        if mobile_active and not self.finished and self.human.alive:
            self.touch.draw(surface, self.human, fonts, scope_active=self.scope_active)

        if self.finished:
            self._draw_match_over(surface, fonts)
        elif self.leave_confirm.active:
            self.leave_confirm.draw(surface, fonts)

    def _draw_match_over(self, surface: pygame.Surface, fonts: Dict[str, pygame.font.Font]) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 14, 20, 190))
        surface.blit(overlay, (0, 0))
        draw_panel(surface, (SCREEN_WIDTH // 2 - 310, 120, 620, 500), "MATCH RESULTS", fonts["big"])
        win = fonts["med"].render(f"Winner: {self.winner_name}", True, COLOR_ACCENT)
        surface.blit(win, win.get_rect(center=(SCREEN_WIDTH // 2, 198)))

        ranked = sorted(self.players, key=lambda p: (p.kills, -p.deaths, p.score), reverse=True)
        hdr = fonts["small"].render("RANK  PLAYER                    KILLS   DEATHS   SCORE", True, COLOR_TEXT_DIM)
        surface.blit(hdr, (SCREEN_WIDTH // 2 - 260, 236))
        for i, p in enumerate(ranked[:7]):
            col = COLOR_PRIMARY if p.id == self.human.id else COLOR_TEXT
            row = fonts["small"].render(
                f"#{i + 1:<3}  {p.name:<22}   {p.kills:>4}     {p.deaths:>4}    {p.score:>5}",
                True,
                col,
            )
            surface.blit(row, (SCREEN_WIDTH // 2 - 260, 268 + i * 32))

        self.done_btn.draw(surface, fonts["med"])


class MultiplayerMatchView:
    """Renders authoritative server snapshots and transmits local inputs."""

    def __init__(
        self,
        client: MultiplayerClient,
        profile: PlayerProfile,
        db: Database,
        audio: SoundManager,
        face_cache: FaceSurfaceCache,
        lobby_data: Dict,
        game_settings: Optional[GameSettings] = None,
    ) -> None:
        self.client = client
        self.profile = profile
        self.db = db
        self.audio = audio
        self.face_cache = face_cache
        self.game_settings = game_settings or GameSettings()

        self.map_key = lobby_data.get("map_key", "tharavaadu")
        self.no_gravity = bool(lobby_data.get("no_gravity", False))
        self.room_code = lobby_data.get("code", "")
        self.game_map: GameMap = build_map(self.map_key)
        self.camera = Camera()

        # Store peer face b64 strings from lobby
        self.peer_faces_b64: Dict[str, Optional[str]] = {
            m["player_id"]: m.get("face_b64") for m in lobby_data.get("members", [])
        }
        self.players_map: Dict[str, Player] = {}
        self.bullets: List[Bullet] = []
        self.grenades: List[Grenade] = []
        self.particles: List[Particle] = []
        self.kill_feed: List[str] = []
        self.time_remaining = float(DEFAULT_MATCH_TIME)
        self.finished = False
        self.winner_name = ""
        self.aborted = False
        self.recorded_stats = False
        self.scope_active = False
        self._world_buf: Optional[pygame.Surface] = None
        self.touch = MobileTouchController()
        self.leave_confirm = LeaveMatchConfirmDialog(self._exit, self.game_settings)
        self.done_btn = Button((SCREEN_WIDTH // 2 - 110, 560, 220, 48), "Back to Lobby", self._exit, accent=True)

    def _exit(self) -> None:
        self.aborted = True

    def update(self, dt: float, events: List[pygame.event.Event]) -> None:
        if self.finished:
            for ev in events:
                if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_ESCAPE, pygame.K_RETURN):
                    self.aborted = True
                    return
                self.done_btn.handle_event(ev)
        else:
            self.leave_confirm.handle_events(events)

        lobby, snap, _ = self.client.get_state()
        if lobby:
            for m in lobby.get("members", []):
                if m.get("face_b64"):
                    self.peer_faces_b64[m["player_id"]] = m["face_b64"]

        if snap:
            if snap.get("map_key") and snap["map_key"] != self.game_map.key:
                self.game_map = build_map(snap["map_key"])
            self.no_gravity = bool(snap.get("no_gravity", self.no_gravity))
            self.time_remaining = float(snap.get("time_remaining", 0.0))
            self.kill_feed = list(snap.get("kill_feed", []))

            seen_ids = set()
            for pdata in snap.get("players", []):
                pid = pdata["id"]
                seen_ids.add(pid)
                if pid not in self.players_map:
                    self.players_map[pid] = Player(
                        player_id=pid,
                        name=pdata["name"],
                        x=pdata["x"],
                        y=pdata["y"],
                        suit_color=tuple(pdata.get("suit_color", [86, 128, 78])),
                        jetpack_color=tuple(pdata.get("jetpack_color", [120, 132, 148])),
                    )
                self.players_map[pid].apply_snapshot(pdata)

            for dead_id in list(self.players_map.keys()):
                if dead_id not in seen_ids:
                    self.players_map.pop(dead_id, None)

            self.bullets = [
                Bullet(
                    id=b["id"],
                    owner_id="",
                    weapon_key="",
                    x=b["x"],
                    y=b["y"],
                    vx=b["vx"],
                    vy=b["vy"],
                    damage=0,
                    max_range=1000,
                    color=tuple(b.get("color", [255, 220, 110])),
                )
                for b in snap.get("bullets", [])
            ]
            self.grenades = [
                Grenade(id=g["id"], owner_id="", x=g["x"], y=g["y"], vx=0, vy=0)
                for g in snap.get("grenades", [])
            ]

            active_map = {pk["id"]: pk["active"] for pk in snap.get("pickups", [])}
            for pk in self.game_map.pickups:
                if pk.id in active_map:
                    pk.cooldown = 0.0 if active_map[pk.id] else 5.0

            for ev in snap.get("events", []):
                kind = ev.get("kind", "")
                if kind.startswith("shoot:"):
                    self.audio.play(kind, 0.35)
                elif kind in ("hit", "kill", "explosion", "melee", "throw"):
                    self.audio.play(kind, 0.55)
                    if kind == "explosion":
                        self.camera.trigger_shake(9.0, 0.22)

            if snap.get("state") == "finished":
                self.finished = True
                self.winner_name = snap.get("winner") or "Match Over"
                local = self.players_map.get(self.client.player_id or "")
                if local and not self.recorded_stats:
                    self.recorded_stats = True
                    self.db.record_match(
                        profile=self.profile,
                        map_key=self.game_map.key,
                        mode="Online Multiplayer",
                        winner_name=self.winner_name,
                        kills=local.kills,
                        deaths=local.deaths,
                        score=local.score,
                        won=(self.winner_name == local.name),
                    )

        if any(ev.type == pygame.FINGERDOWN for ev in events):
            self.game_settings.touch_detected = True

        local = self.players_map.get(self.client.player_id or "")
        if not self.finished:
            if self.leave_confirm.active:
                self.client.send_input(PlayerInput())
            else:
                mobile_active = self.game_settings.is_mobile_active()
                if mobile_active:
                    if self.touch.process_events(events) and local is not None and local.alive:
                        self.scope_active = not self.scope_active
                        self.audio.play("ui", 0.35)
                    if local is not None and not local.alive:
                        self.scope_active = False
                        self.touch.reset()
                    inp = self.touch.build_input(local, no_gravity=self.no_gravity)
                else:
                    self.scope_active = _update_scope_state(
                        events,
                        self.scope_active,
                        bool(local is not None and local.alive),
                        self.game_settings,
                        self.audio,
                    )
                    cam_x, cam_y = self.camera.offset()
                    inp = read_local_player_input(local, cam_x, cam_y, events, zoom=self.camera.zoom, game_settings=self.game_settings)
                self.client.send_input(inp)

        if local is not None:
            look_ahead, target_zoom = _camera_scope_params(local, self.scope_active)
            self.camera.update(
                local.box.centerx,
                local.box.centery,
                self.game_map.width,
                self.game_map.height,
                dt,
                aim_angle=local.aim_angle,
                look_ahead=look_ahead,
                target_zoom=target_zoom,
            )
        self.particles = [pt for pt in self.particles if pt.update(dt)]

    def draw(self, surface: pygame.Surface, fonts: Dict[str, pygame.font.Font], time_sec: float) -> None:
        players = list(self.players_map.values())
        local = self.players_map.get(self.client.player_id or "")

        def _peer_face(p: Player, is_local: bool):
            if is_local and self.profile.face_path:
                return self.face_cache.get_from_path(self.profile.face_path, 28)
            return self.face_cache.get_from_b64(p.id, self.peer_faces_b64.get(p.id), 28)

        labels = _hud_key_labels(self.game_settings)
        mobile_active = self.game_settings.is_mobile_active()
        show_aim_laser = mobile_active and self.touch.aim_stick.active and self.touch.aim_stick.norm >= 0.14
        self._world_buf = _render_world_view(
            screen=surface,
            camera=self.camera,
            game_map=self.game_map,
            players=players,
            bullets=self.bullets,
            grenades=self.grenades,
            particles=self.particles,
            local_player=local,
            scope_active=self.scope_active,
            time_sec=time_sec,
            fonts=fonts,
            face_lookup=_peer_face,
            cached_buf=self._world_buf,
            scope_key_label=labels["scope"],
            show_aim_laser=show_aim_laser,
        )

        show_tab = bool(pygame.key.get_pressed()[pygame.K_TAB])
        draw_hud(
            surface=surface,
            local_player=local,
            time_remaining=self.time_remaining,
            players=players,
            kill_feed=self.kill_feed,
            fonts=fonts,
            show_scoreboard=show_tab,
            room_code=self.room_code,
            no_gravity=self.no_gravity,
            scope_active=self.scope_active,
            key_labels=labels,
            mobile_mode=mobile_active,
        )
        if mobile_active and not self.finished and local is not None and local.alive:
            self.touch.draw(surface, local, fonts, scope_active=self.scope_active)

        if self.finished:
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((10, 14, 20, 190))
            surface.blit(overlay, (0, 0))
            draw_panel(surface, (SCREEN_WIDTH // 2 - 310, 120, 620, 500), "MULTIPLAYER RESULTS", fonts["big"])
            win = fonts["med"].render(f"Winner: {self.winner_name}", True, COLOR_ACCENT)
            surface.blit(win, win.get_rect(center=(SCREEN_WIDTH // 2, 198)))
            ranked = sorted(players, key=lambda p: (p.kills, -p.deaths, p.score), reverse=True)
            for i, p in enumerate(ranked[:7]):
                col = COLOR_PRIMARY if (local and p.id == local.id) else COLOR_TEXT
                row = fonts["small"].render(
                    f"#{i + 1:<3}  {p.name:<22}   {p.kills:>4}     {p.deaths:>4}    {p.score:>5}",
                    True,
                    col,
                )
                surface.blit(row, (SCREEN_WIDTH // 2 - 260, 260 + i * 32))
            self.done_btn.draw(surface, fonts["med"])
        elif self.leave_confirm.active:
            self.leave_confirm.draw(surface, fonts)

