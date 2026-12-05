"""AABB platform collision resolution and segment raycasts."""

from typing import Iterable, List, Optional, Tuple


class RectBox:
    """Lightweight axis-aligned bounding box compatible with headless servers and Pygame."""

    __slots__ = ("x", "y", "w", "h")

    def __init__(self, x: float, y: float, w: float, h: float) -> None:
        self.x = float(x)
        self.y = float(y)
        self.w = float(w)
        self.h = float(h)

    @property
    def left(self) -> float:
        return self.x

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def top(self) -> float:
        return self.y

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def centerx(self) -> float:
        return self.x + self.w * 0.5

    @property
    def centery(self) -> float:
        return self.y + self.h * 0.5

    @property
    def center(self) -> Tuple[float, float]:
        return (self.centerx, self.centery)

    def colliderect(self, other: "RectBox") -> bool:
        return (
            self.left < other.right
            and self.right > other.left
            and self.top < other.bottom
            and self.bottom > other.top
        )

    def inflate(self, dx: float, dy: float) -> "RectBox":
        return RectBox(self.x - dx * 0.5, self.y - dy * 0.5, self.w + dx, self.h + dy)

    def copy(self) -> "RectBox":
        return RectBox(self.x, self.y, self.w, self.h)


def resolve_x(box: RectBox, vx: float, platforms: Iterable[RectBox], world_width: float) -> float:
    """Resolve horizontal collisions against solid platforms and world bounds."""
    for plat in platforms:
        if box.colliderect(plat):
            if vx > 0:
                box.x = plat.left - box.w
            elif vx < 0:
                box.x = plat.right
            vx = 0.0

    if box.x < 0.0:
        box.x = 0.0
        vx = 0.0
    elif box.right > world_width:
        box.x = world_width - box.w
        vx = 0.0
    return vx


def resolve_y(
    box: RectBox,
    vy: float,
    platforms: Iterable[RectBox],
    world_height: float,
) -> Tuple[float, bool]:
    """Resolve vertical collisions; returns (updated_vy, on_ground)."""
    on_ground = False
    for plat in platforms:
        if box.colliderect(plat):
            if vy > 0:
                box.y = plat.top - box.h
                vy = 0.0
                on_ground = True
            elif vy < 0:
                box.y = plat.bottom
                vy = 0.0

    if box.y < 0.0:
        box.y = 0.0
        if vy < 0:
            vy = 0.0
    elif box.bottom > world_height:
        box.y = world_height - box.h
        vy = 0.0
        on_ground = True

    return vy, on_ground


def segment_intersects_rect(
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    rect: RectBox,
) -> Optional[Tuple[float, float]]:
    """Return earliest intersection point along segment p1->p2 with rect, or None."""
    x1, y1 = p1
    x2, y2 = p2
    dx = x2 - x1
    dy = y2 - y1

    t0 = 0.0
    t1 = 1.0

    checks: List[Tuple[float, float]] = [
        (-dx, x1 - rect.left),
        (dx, rect.right - x1),
        (-dy, y1 - rect.top),
        (dy, rect.bottom - y1),
    ]

    for p, q in checks:
        if abs(p) < 1e-8:
            if q < 0.0:
                return None
        else:
            r = q / p
            if p < 0.0:
                if r > t1:
                    return None
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return None
                if r < t1:
                    t1 = r

    return (x1 + t0 * dx, y1 + t0 * dy)


def has_line_of_sight(
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    platforms: Iterable[RectBox],
) -> bool:
    """Return True when no solid platform blocks the segment between p1 and p2."""
    for plat in platforms:
        if segment_intersects_rect(p1, p2, plat) is not None:
            return False
    return True

