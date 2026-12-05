"""Projectiles, grenades, explosion physics, and particle effects."""

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

from game.collision import RectBox, segment_intersects_rect
from settings import GRAVITY, GRENADE_DAMAGE, GRENADE_FUSE, GRENADE_RADIUS


@dataclass
class Bullet:
    """High-velocity projectile fired by a player or bot."""

    id: int
    owner_id: str
    weapon_key: str
    x: float
    y: float
    vx: float
    vy: float
    damage: int
    max_range: float
    color: Tuple[int, int, int]
    distance_traveled: float = 0.0
    alive: bool = True

    def update(self, dt: float, platforms: List[RectBox], world_w: int, world_h: int) -> Optional[Tuple[float, float]]:
        """Advance bullet; return impact (x, y) if it hits terrain or goes out of range."""
        if not self.alive:
            return None

        prev_pos = (self.x, self.y)
        nx = self.x + self.vx * dt
        ny = self.y + self.vy * dt
        step_dist = math.hypot(nx - self.x, ny - self.y)
        self.distance_traveled += step_dist

        if nx < 0 or nx > world_w or ny < 0 or ny > world_h or self.distance_traveled >= self.max_range:
            self.alive = False
            return (nx, ny)

        for plat in platforms:
            hit = segment_intersects_rect(prev_pos, (nx, ny), plat)
            if hit is not None:
                self.x, self.y = hit
                self.alive = False
                return hit

        self.x = nx
        self.y = ny
        return None


@dataclass
class Grenade:
    """Bouncing timed explosive thrown in an arc."""

    id: int
    owner_id: str
    x: float
    y: float
    vx: float
    vy: float
    fuse: float = GRENADE_FUSE
    damage: int = GRENADE_DAMAGE
    radius: float = GRENADE_RADIUS
    alive: bool = True

    def update(self, dt: float, platforms: List[RectBox], world_w: int, world_h: int) -> bool:
        """Advance grenade physics; return True on the tick it explodes."""
        if not self.alive:
            return False

        self.fuse -= dt
        self.vy += GRAVITY * 0.85 * dt

        next_x = self.x + self.vx * dt
        box_x = RectBox(next_x - 6, self.y - 6, 12, 12)
        bounced_x = False
        for plat in platforms:
            if box_x.colliderect(plat):
                self.vx = -self.vx * 0.55
                bounced_x = True
                break
        if not bounced_x:
            if next_x < 12 or next_x > world_w - 12:
                self.vx = -self.vx * 0.55
            else:
                self.x = next_x

        next_y = self.y + self.vy * dt
        box_y = RectBox(self.x - 6, next_y - 6, 12, 12)
        bounced_y = False
        for plat in platforms:
            if box_y.colliderect(plat):
                self.vy = -self.vy * 0.45
                self.vx *= 0.78
                bounced_y = True
                break
        if not bounced_y:
            if next_y < 12 or next_y > world_h - 12:
                self.vy = -self.vy * 0.45
                self.vx *= 0.78
            else:
                self.y = next_y

        if self.fuse <= 0.0:
            self.alive = False
            return True
        return False


@dataclass
class Particle:
    """Visual spark, jetpack flame, blood/hit burst, or explosion debris."""

    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    size: float
    color: Tuple[int, int, int]
    gravity_scale: float = 0.0

    def update(self, dt: float) -> bool:
        self.life -= dt
        if self.life <= 0.0:
            return False
        self.vy += GRAVITY * self.gravity_scale * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        return True

