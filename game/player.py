"""Player entity, combat state, animations, and custom-face character rendering."""

import math
import random
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

from game.bullet import Bullet, Grenade
from game.collision import RectBox, resolve_x, resolve_y
from game.jetpack import Jetpack
from game.physics import apply_horizontal_physics, apply_vertical_physics
from game.weapon import WeaponSlot
from settings import (
    GRENADE_SPEED,
    JETPACK_BOOST_DURATION,
    JETPACK_MAX_RISE_SPEED,
    JUMP_VELOCITY,
    MAX_GRENADES,
    MELEE_ANIM_DURATION,
    MELEE_COOLDOWN,
    MELEE_DAMAGE,
    MELEE_RANGE,
    PLAYER_HEIGHT,
    PLAYER_MAX_HP,
    PLAYER_WIDTH,
    RESPAWN_TIME,
    SPAWN_INVULN_TIME,
)


@dataclass
class PlayerInput:
    """Normalized frame input for a human player, AI bot, or networked client."""

    move_dir: float = 0.0     # -1.0 (left) to +1.0 (right)
    jump: bool = False
    jetpack: bool = False
    descend: bool = False
    aim_angle: float = 0.0    # radians
    shoot: bool = False
    reload: bool = False
    throw_grenade: bool = False
    melee: bool = False
    switch_weapon: Optional[int] = None


class Player:
    """Playable character (human, AI bot, or remote player) with physics and weapons."""

    def __init__(
        self,
        player_id: str,
        name: str,
        x: float,
        y: float,
        suit_color: Tuple[int, int, int] = (86, 128, 78),
        jetpack_color: Tuple[int, int, int] = (120, 132, 148),
        face_path: Optional[str] = None,
        is_bot: bool = False,
    ) -> None:
        self.id = player_id
        self.name = name
        self.box = RectBox(x, y, PLAYER_WIDTH, PLAYER_HEIGHT)
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False

        self.suit_color = suit_color
        self.jetpack_color = jetpack_color
        self.face_path = face_path
        self.is_bot = is_bot

        self.hp = PLAYER_MAX_HP
        self.max_hp = PLAYER_MAX_HP
        self.alive = True
        self.respawn_timer = 0.0
        self.invuln_timer = SPAWN_INVULN_TIME

        self.jetpack = Jetpack()
        self.weapons: List[WeaponSlot] = [WeaponSlot("pistol"), WeaponSlot("rifle")]
        self.active_slot = 1  # Start with rifle selected, pistol as backup
        self.grenades = MAX_GRENADES

        self.aim_angle = 0.0
        self.facing = 1
        self.walk_phase = 0.0
        self.muzzle_flash_timer = 0.0
        self.hit_flash_timer = 0.0
        self.melee_cooldown = 0.0
        self.melee_timer = 0.0
        self.unlimited_jetpack_timer = 0.0
        self._prev_jump = False
        self._prev_shoot = False
        self._prev_grenade = False
        self._prev_melee = False

        self.kills = 0
        self.deaths = 0
        self.score = 0
        self.damage_dealt = 0

    @property
    def current_weapon(self) -> WeaponSlot:
        return self.weapons[self.active_slot]

    @property
    def head_center(self) -> Tuple[float, float]:
        return (self.box.centerx, self.box.y + 13)

    @property
    def gun_pivot(self) -> Tuple[float, float]:
        return (self.box.centerx, self.box.y + 28)

    def spawn(self, x: float, y: float) -> None:
        self.box.x = x
        self.box.y = y
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.hp = self.max_hp
        self.alive = True
        self.respawn_timer = 0.0
        self.invuln_timer = SPAWN_INVULN_TIME
        self.jetpack.reset()
        self.weapons = [WeaponSlot("pistol"), WeaponSlot("rifle")]
        self.active_slot = 1
        self.grenades = MAX_GRENADES
        self.muzzle_flash_timer = 0.0
        self.hit_flash_timer = 0.0
        self.melee_cooldown = 0.0
        self.melee_timer = 0.0
        self.unlimited_jetpack_timer = 0.0

    def activate_jetpack_boost(self, duration: float = JETPACK_BOOST_DURATION) -> None:
        self.unlimited_jetpack_timer = max(self.unlimited_jetpack_timer, duration)
        self.jetpack.fuel = self.jetpack.max_fuel

    def equip_weapon(self, weapon_key: str) -> None:
        if weapon_key == "pistol":
            self.weapons[0].refill()
            self.active_slot = 0
            return
        self.weapons[1] = WeaponSlot(weapon_key)
        self.active_slot = 1

    def take_damage(self, amount: int) -> bool:
        """Apply damage; return True if this hit eliminated the player."""
        if not self.alive or self.invuln_timer > 0.0:
            return False
        self.hp = max(0, self.hp - amount)
        self.hit_flash_timer = 0.14
        if self.hp <= 0:
            self.alive = False
            self.respawn_timer = RESPAWN_TIME
            self.deaths += 1
            return True
        return False

    def heal(self, amount: int) -> int:
        if not self.alive:
            return 0
        before = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        return self.hp - before

    def update(
        self,
        dt: float,
        inp: PlayerInput,
        platforms: List[RectBox],
        world_w: int,
        world_h: int,
        next_bullet_id: callable,
        next_grenade_id: callable,
        no_gravity: bool = False,
        unlimited_jetpack: bool = False,
    ) -> Tuple[List[Bullet], Optional[Grenade], List[str]]:
        """Advance player physics, weapons, and return (new_bullets, new_grenade, events)."""
        events: List[str] = []
        new_bullets: List[Bullet] = []
        new_grenade: Optional[Grenade] = None

        if self.muzzle_flash_timer > 0.0:
            self.muzzle_flash_timer = max(0.0, self.muzzle_flash_timer - dt)
        if self.hit_flash_timer > 0.0:
            self.hit_flash_timer = max(0.0, self.hit_flash_timer - dt)
        if self.melee_cooldown > 0.0:
            self.melee_cooldown = max(0.0, self.melee_cooldown - dt)
        if self.melee_timer > 0.0:
            self.melee_timer = max(0.0, self.melee_timer - dt)
        if self.unlimited_jetpack_timer > 0.0:
            self.unlimited_jetpack_timer = max(0.0, self.unlimited_jetpack_timer - dt)

        if not self.alive:
            self.respawn_timer = max(0.0, self.respawn_timer - dt)
            return new_bullets, new_grenade, events

        if self.invuln_timer > 0.0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)

        # Aim & facing
        self.aim_angle = inp.aim_angle
        self.facing = 1 if math.cos(self.aim_angle) >= 0.0 else -1

        # Weapon switching
        if inp.switch_weapon is not None and 0 <= inp.switch_weapon < len(self.weapons):
            if inp.switch_weapon != self.active_slot:
                self.active_slot = inp.switch_weapon
                events.append("switch")

        for w in self.weapons:
            if w.update(dt):
                events.append("reload_done")

        if inp.reload:
            if self.current_weapon.start_reload():
                events.append("reload_start")

        # Horizontal movement
        self.vx = apply_horizontal_physics(self.vx, inp.move_dir, self.on_ground, dt)

        # Jump (edge-triggered when grounded, skipped in zero gravity)
        jump_pressed = inp.jump and not self._prev_jump
        self._prev_jump = inp.jump
        if (not no_gravity) and jump_pressed and self.on_ground:
            self.vy = JUMP_VELOCITY
            self.on_ground = False
            events.append("jump")

        # Jetpack thrust (unlimited fuel in No Gravity mode or while 1-min boost active)
        thrust_accel = self.jetpack.update(
            dt,
            inp.jetpack,
            self.on_ground,
            unlimited=(unlimited_jetpack or no_gravity or self.unlimited_jetpack_timer > 0.0),
        )
        self.vy = apply_vertical_physics(
            self.vy,
            thrust_accel,
            JETPACK_MAX_RISE_SPEED,
            dt,
            no_gravity=no_gravity,
            descend=inp.descend,
        )

        # Integrate position and resolve collisions separately per axis
        self.box.x += self.vx * dt
        self.vx = resolve_x(self.box, self.vx, platforms, float(world_w))

        self.box.y += self.vy * dt
        self.vy, self.on_ground = resolve_y(self.box, self.vy, platforms, float(world_h))

        if self.on_ground and abs(self.vx) > 20.0:
            self.walk_phase += abs(self.vx) * dt * 0.06
        else:
            self.walk_phase = 0.0

        # Shooting
        weapon = self.current_weapon
        wants_shot = inp.shoot if weapon.spec["auto"] else (inp.shoot and not self._prev_shoot)
        self._prev_shoot = inp.shoot

        if wants_shot and weapon.consume_shot():
            spec = weapon.spec
            px, py = self.gun_pivot
            barrel_len = spec["length"] + 6
            muzzle_x = px + math.cos(self.aim_angle) * barrel_len
            muzzle_y = py + math.sin(self.aim_angle) * barrel_len
            for _ in range(spec["pellets"]):
                angle = self.aim_angle + random.uniform(-spec["spread"], spec["spread"])
                b_vx = math.cos(angle) * spec["bullet_speed"]
                b_vy = math.sin(angle) * spec["bullet_speed"]
                new_bullets.append(
                    Bullet(
                        id=next_bullet_id(),
                        owner_id=self.id,
                        weapon_key=weapon.key,
                        x=muzzle_x,
                        y=muzzle_y,
                        vx=b_vx,
                        vy=b_vy,
                        damage=spec["damage"],
                        max_range=spec["range"],
                        color=spec["color"],
                    )
                )
            self.muzzle_flash_timer = 0.055
            events.append(f"shoot:{weapon.key}")
        elif wants_shot and weapon.ammo_in_mag == 0 and not weapon.reloading:
            events.append("empty")

        # Grenade throw
        throw_pressed = inp.throw_grenade and not self._prev_grenade
        self._prev_grenade = inp.throw_grenade
        if throw_pressed and self.grenades > 0:
            self.grenades -= 1
            px, py = self.gun_pivot
            new_grenade = Grenade(
                id=next_grenade_id(),
                owner_id=self.id,
                x=px + math.cos(self.aim_angle) * 18,
                y=py + math.sin(self.aim_angle) * 18,
                vx=math.cos(self.aim_angle) * GRENADE_SPEED + self.vx * 0.25,
                vy=math.sin(self.aim_angle) * GRENADE_SPEED - 110.0,
            )
            events.append("grenade")

        # Melee strike (Mini Militia close-range slash / lunge)
        melee_pressed = inp.melee and not self._prev_melee
        self._prev_melee = inp.melee
        if melee_pressed and self.melee_cooldown <= 0.0:
            self.melee_timer = MELEE_ANIM_DURATION
            self.melee_cooldown = MELEE_COOLDOWN
            self.vx += math.cos(self.aim_angle) * 120.0
            events.append("melee")

        return new_bullets, new_grenade, events

    def to_snapshot(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "x": round(self.box.x, 1),
            "y": round(self.box.y, 1),
            "vx": round(self.vx, 1),
            "vy": round(self.vy, 1),
            "on_ground": self.on_ground,
            "aim_angle": round(self.aim_angle, 3),
            "hp": self.hp,
            "alive": self.alive,
            "respawn_timer": round(self.respawn_timer, 2),
            "invuln_timer": round(self.invuln_timer, 2),
            "fuel": round(self.jetpack.fuel, 1),
            "thrusting": self.jetpack.is_thrusting,
            "weapon": self.current_weapon.key,
            "ammo": self.current_weapon.ammo_in_mag,
            "reserve": self.current_weapon.reserve_ammo,
            "reloading": self.current_weapon.reloading,
            "grenades": self.grenades,
            "kills": self.kills,
            "deaths": self.deaths,
            "score": self.score,
            "suit_color": list(self.suit_color),
            "jetpack_color": list(self.jetpack_color),
            "face_path": self.face_path,
            "is_bot": self.is_bot,
            "muzzle_flash": self.muzzle_flash_timer > 0.0,
            "melee_active": self.melee_timer > 0.0,
            "jetpack_boost": round(self.unlimited_jetpack_timer, 1),
        }

    def apply_snapshot(self, data: Dict) -> None:
        self.box.x = float(data["x"])
        self.box.y = float(data["y"])
        self.vx = float(data.get("vx", 0.0))
        self.vy = float(data.get("vy", 0.0))
        self.on_ground = bool(data.get("on_ground", False))
        self.aim_angle = float(data.get("aim_angle", 0.0))
        self.facing = 1 if math.cos(self.aim_angle) >= 0.0 else -1
        self.hp = int(data["hp"])
        self.alive = bool(data["alive"])
        self.respawn_timer = float(data.get("respawn_timer", 0.0))
        self.invuln_timer = float(data.get("invuln_timer", 0.0))
        self.jetpack.fuel = float(data.get("fuel", 100.0))
        self.jetpack.is_thrusting = bool(data.get("thrusting", False))
        w_key = data.get("weapon", "rifle")
        if self.current_weapon.key != w_key:
            self.equip_weapon(w_key)
        self.current_weapon.ammo_in_mag = int(data.get("ammo", self.current_weapon.mag_size))
        self.current_weapon.reserve_ammo = int(data.get("reserve", self.current_weapon.reserve_max))
        self.current_weapon.reloading = bool(data.get("reloading", False))
        self.grenades = int(data.get("grenades", 0))
        self.kills = int(data.get("kills", 0))
        self.deaths = int(data.get("deaths", 0))
        self.score = int(data.get("score", 0))
        self.unlimited_jetpack_timer = float(data.get("jetpack_boost", 0.0))
        if data.get("melee_active"):
            self.melee_timer = max(self.melee_timer, 0.12)
        if data.get("muzzle_flash"):
            self.muzzle_flash_timer = 0.05


def resolve_melee_targets(attacker: Player, players: Iterable[Player]) -> List[Tuple[Player, bool]]:
    """Apply Mini Militia close-range melee damage/knockback; return list of (target, killed)."""
    hits: List[Tuple[Player, bool]] = []
    ax, ay = attacker.box.center
    fwd_x = math.cos(attacker.aim_angle)
    fwd_y = math.sin(attacker.aim_angle)
    for target in players:
        if target.id == attacker.id or not target.alive:
            continue
        dx = target.box.centerx - ax
        dy = target.box.centery - ay
        dist = math.hypot(dx, dy)
        if dist > MELEE_RANGE:
            continue
        dot = (dx * fwd_x + dy * fwd_y) / max(1.0, dist)
        if dist <= 34.0 or dot >= 0.15:
            target.vx += fwd_x * 260.0
            target.vy = min(target.vy, 0.0) - 95.0
            attacker.damage_dealt += MELEE_DAMAGE
            killed = target.take_damage(MELEE_DAMAGE)
            hits.append((target, killed))
    return hits


def apply_pickup_to_player(player: Player, pickup) -> bool:
    """Apply weapon, health, 1-min jetpack boost, or grenade pickup; return True if consumed."""
    if pickup.kind == "weapon":
        player.equip_weapon(pickup.value)
        return True
    if pickup.kind == "health" and player.hp < player.max_hp:
        player.heal(int(pickup.value))
        return True
    if pickup.kind == "jetpack_boost":
        dur = float(pickup.value) if pickup.value else JETPACK_BOOST_DURATION
        player.activate_jetpack_boost(dur)
        return True
    if pickup.kind == "grenade" and player.grenades < MAX_GRENADES:
        player.grenades = min(MAX_GRENADES, player.grenades + int(pickup.value))
        return True
    return False

