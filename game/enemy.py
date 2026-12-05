"""AI Bot controller that navigates platforms, uses jetpack, collects weapons, and fights."""

import math
import random
from typing import List, Optional

from game.collision import has_line_of_sight
from game.map import GameMap
from game.player import Player, PlayerInput
from settings import MELEE_RANGE


class BotAI:
    """Tactical AI brain producing PlayerInput for an autonomous opponent."""

    def __init__(self, bot_id: str, difficulty: float = 0.78) -> None:
        self.bot_id = bot_id
        self.difficulty = max(0.3, min(1.0, difficulty))
        self.strafe_dir = random.choice([-1.0, 1.0])
        self.strafe_timer = random.uniform(0.8, 2.0)
        self.jetpack_burst_timer = 0.0
        self.reaction_delay = 0.0
        self.aim_error = 0.0
        self.aim_wobble_timer = 0.0

    def decide(
        self,
        bot: Player,
        players: List[Player],
        game_map: GameMap,
        dt: float,
        no_gravity: bool = False,
    ) -> PlayerInput:
        if not bot.alive:
            return PlayerInput()

        self.strafe_timer -= dt
        if self.strafe_timer <= 0.0:
            self.strafe_dir = random.choice([-1.0, 1.0])
            self.strafe_timer = random.uniform(0.7, 1.8)

        self.aim_wobble_timer -= dt
        if self.aim_wobble_timer <= 0.0:
            spread_bias = (1.0 - self.difficulty) * 0.28 + 0.03
            self.aim_error = random.uniform(-spread_bias, spread_bias)
            self.aim_wobble_timer = random.uniform(0.18, 0.45)

        target = self._find_nearest_enemy(bot, players)
        inp = PlayerInput()

        # Check if bot wants a better weapon or medkit nearby
        desired_pickup = self._find_useful_pickup(bot, game_map)

        if target is None:
            inp.move_dir = self.strafe_dir * 0.6
            return inp

        bx, by = bot.box.center
        tx, ty = target.box.center
        dx = tx - bx
        dy = ty - by
        dist = math.hypot(dx, dy)
        los = has_line_of_sight((bx, by), (tx, ty), game_map.platforms)

        # Navigation: move toward pickup if low HP or pistol-only, else engage target
        nav_x, nav_y = tx, ty
        if desired_pickup is not None:
            nav_x, nav_y = desired_pickup.x, desired_pickup.y

        nav_dx = nav_x - bx
        nav_dy = nav_y - by

        if desired_pickup is not None:
            inp.move_dir = 1.0 if nav_dx > 16 else (-1.0 if nav_dx < -16 else 0.0)
        elif dist > 360 or not los:
            inp.move_dir = 1.0 if dx > 25 else (-1.0 if dx < -25 else self.strafe_dir)
        elif dist < 140:
            inp.move_dir = -1.0 if dx > 0 else 1.0
        else:
            inp.move_dir = self.strafe_dir * 0.85

        # Vertical navigation: jump & jetpack when target/pickup is higher, or free-fly in no-gravity mode
        if no_gravity:
            if nav_dy < -45 and by > 100:
                inp.jetpack = True
            elif nav_dy > 60:
                inp.descend = True
        else:
            needs_climb = nav_dy < -65 or (abs(bot.vx) < 12.0 and abs(inp.move_dir) > 0.2)
            if needs_climb:
                if bot.on_ground and random.random() < 0.25:
                    inp.jump = True
                elif bot.jetpack.fuel > 25.0:
                    self.jetpack_burst_timer = random.uniform(0.25, 0.55)

            if self.jetpack_burst_timer > 0.0:
                self.jetpack_burst_timer -= dt
                if bot.jetpack.fuel > 8.0 and by > 110:
                    inp.jetpack = True
            elif not bot.on_ground and bot.vy > 360.0 and bot.jetpack.fuel > 20.0:
                # Break hard falls with brief jetpack cushion
                inp.jetpack = True

        # Aim with slight lead and human-like jitter
        lead_time = min(0.35, dist / 1100.0)
        lead_x = tx + target.vx * lead_time * 0.65
        lead_y = ty + target.vy * lead_time * 0.45
        inp.aim_angle = math.atan2(lead_y - by, lead_x - bx) + self.aim_error

        # Shoot or melee strike when close
        max_engage = bot.current_weapon.spec["range"] * 0.92
        if los and dist <= MELEE_RANGE * 0.92 and bot.melee_cooldown <= 0.0 and random.random() < 0.35 * self.difficulty:
            inp.melee = True
        elif los and dist <= max_engage:
            inp.shoot = True
            if (
                bot.grenades > 0
                and 180 < dist < 440
                and abs(dy) < 120
                and random.random() < 0.008 * self.difficulty
            ):
                inp.throw_grenade = True
        elif bot.current_weapon.ammo_in_mag < bot.current_weapon.mag_size * 0.4:
            inp.reload = True

        return inp

    @staticmethod
    def _find_nearest_enemy(bot: Player, players: List[Player]) -> Optional[Player]:
        bx, by = bot.box.center
        best = None
        best_dist = float("inf")
        for p in players:
            if p.id == bot.id or not p.alive:
                continue
            d = math.hypot(p.box.centerx - bx, p.box.centery - by)
            if d < best_dist:
                best_dist = d
                best = p
        return best

    @staticmethod
    def _find_useful_pickup(bot: Player, game_map: GameMap):
        bx, by = bot.box.center
        best = None
        best_dist = 360.0
        for p in game_map.pickups:
            if not p.active:
                continue
            useful = (
                (p.kind == "health" and bot.hp < 65)
                or (p.kind == "jetpack_boost" and bot.unlimited_jetpack_timer <= 5.0)
                or (p.kind == "weapon" and bot.current_weapon.key == "pistol")
            )
            if not useful:
                continue
            d = math.hypot(p.x - bx, p.y - by)
            if d < best_dist:
                best_dist = d
                best = p
        return best

