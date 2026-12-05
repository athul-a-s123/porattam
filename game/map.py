"""Original 2D tactical arenas, pickups, spawn points, and camera system."""

from dataclasses import dataclass, field
import math
from typing import Dict, List, Optional, Set, Tuple

from game.collision import RectBox
from settings import SCREEN_HEIGHT, SCREEN_WIDTH


@dataclass
class PickupNode:
    """Respawning 3D Mini Militia powerup node: health, 1-min unlimited jetpack, or gun."""

    id: int
    kind: str         # "weapon", "health", "jetpack_boost"
    value: str        # weapon key ("m4", "shotgun", "sniper", "deagle", etc.) or amount/seconds
    x: float
    y: float
    respawn_time: float = 12.0
    cooldown: float = 0.0

    @property
    def active(self) -> bool:
        return self.cooldown <= 0.0

    def box(self) -> RectBox:
        return RectBox(self.x - 16, self.y - 16, 32, 32)


@dataclass
class GameMap:
    """Arena definition with platforms, theme colors, spawns, and pickup nodes."""

    key: str
    name: str
    description: str
    width: int
    height: int
    bg_top: Tuple[int, int, int]
    bg_bottom: Tuple[int, int, int]
    platform_fill: Tuple[int, int, int]
    platform_edge: Tuple[int, int, int]
    accent_color: Tuple[int, int, int]
    platforms: List[RectBox]
    spawn_points: List[Tuple[float, float]]
    pickups: List[PickupNode] = field(default_factory=list)
    decorations: List[Tuple[str, float, float, int]] = field(default_factory=list)
    bridge_indices: Set[int] = field(default_factory=set)
    invisible_collision_indices: Set[int] = field(default_factory=set)
    waterfalls: List[Tuple[float, float, float, float]] = field(default_factory=list)
    rivers: List[Tuple[float, float, float, float]] = field(default_factory=list)

    def update_pickups(self, dt: float) -> None:
        for pickup in self.pickups:
            if pickup.cooldown > 0.0:
                pickup.cooldown = max(0.0, pickup.cooldown - dt)

    def reset_pickups(self) -> None:
        for pickup in self.pickups:
            pickup.cooldown = 0.0


def build_map(map_key: str = "tharavaadu") -> GameMap:
    """Factory returning a fresh instance of THARAVAADU."""
    return _build_tharavaadu()


MAP_LIST: List[Tuple[str, str, str]] = [
    ("tharavaadu", "THARAVAADU", "Expansive Kerala tropical terrain with rocky cliffs, groves & waterfalls"),
]


def _build_tharavaadu() -> GameMap:
    """Big 5200px-wide horizontally scrolling natural Kerala terrain, cliffs & waterfalls battlefield."""
    w, h = 5200, 1360
    g = h - 72  # Base ground elevation = 1288

    platforms: List[RectBox] = []
    hidden_indices: Set[int] = set()

    def add_plat(box: RectBox, hidden: bool = False) -> None:
        idx = len(platforms)
        platforms.append(box)
        if hidden:
            hidden_indices.add(idx)

    # World boundary walls & ceiling (prevent leaving playable area)
    add_plat(RectBox(0, 0, w, 32))
    add_plat(RectBox(0, 0, 32, h))
    add_plat(RectBox(w - 32, 0, 32, h))

    # --- ZONE 1 (0 - 1340px): Coconut Grove Cliffs & Tiered Grassy Lands ---
    add_plat(RectBox(0, g, 1340, 72))                 # Main valley earth ground
    add_plat(RectBox(150, g - 125, 250, 56))          # Chunky mossy rock terrace
    add_plat(RectBox(435, g - 115, 290, 52))          # Rolling mid-valley grassy rock shelf
    add_plat(RectBox(790, g - 175, 225, 52))          # Elevated hillside crag
    add_plat(RectBox(1040, g - 190, 205, 54))         # East grove rocky bluff
    add_plat(RectBox(430, g - 285, 270, 48))          # Coconut canopy rocky shelf
    add_plat(RectBox(820, g - 365, 240, 48))          # Upper cliff stepping land
    add_plat(RectBox(110, g - 415, 250, 48))          # High west cliff ridge

    # --- ZONE 2 (1340 - 2560px): River Gorge, Waterfall & Floating Natural Rock Islands ---
    add_plat(RectBox(1340, g + 30, 1140, 42))         # Shallow stony river bed (walkable!)
    add_plat(RectBox(1495, g - 24, 190, 56))          # West river mossy boulder island
    add_plat(RectBox(1975, g - 28, 195, 60))          # East river rock outcrop
    add_plat(RectBox(1300, g - 135, 300, 48))         # West gorge grassy rock land
    add_plat(RectBox(1660, g - 150, 340, 52))         # Central waterfall mossy rock land
    add_plat(RectBox(2050, g - 130, 320, 48))         # East gorge grassy rock shelf
    add_plat(RectBox(1410, g - 355, 340, 58))         # Waterfall cliff rocky shelf
    add_plat(RectBox(1820, g - 310, 240, 74))         # Floating central crag rock island
    add_plat(RectBox(1920, g - 470, 320, 52))         # Upper gorge rock shelf
    add_plat(RectBox(1410, g - 575, 270, 48))         # Mountain sniper crag

    # --- ZONE 3 (2480 - 3980px): Rolling Hillside Plateaus & Canyon Terraces ---
    add_plat(RectBox(2480, g - 18, 1500, 90))         # Elevated grassy hill plateau
    add_plat(RectBox(2560, g - 165, 260, 52))         # West hill mossy rock terrace
    add_plat(RectBox(2950, g - 160, 420, 54))         # Central terraced hillside land
    add_plat(RectBox(3040, g - 230, 240, 48))         # Upper central grassy bluff
    add_plat(RectBox(3100, g - 88, 130, 70))          # Natural earth & stone mound step
    add_plat(RectBox(2720, g - 360, 290, 48))         # Treetop crag island
    add_plat(RectBox(3450, g - 190, 280, 52))         # East hillside rocky terrace
    add_plat(RectBox(3390, g - 385, 300, 48))         # High valley lookout cliff
    add_plat(RectBox(3000, g - 535, 340, 50))         # Sky ridge plateau

    # --- ZONE 4 (3980 - 5200px): Cascading Waterfall Cliff & Eastern Mountain Ridges ---
    add_plat(RectBox(3980, g + 24, 620, 48))          # Waterfall stream basin
    add_plat(RectBox(4600, g - 12, 600, 84))          # East forest ridge ground
    add_plat(RectBox(3910, g - 140, 320, 48))         # Stream gorge mossy rock land
    add_plat(RectBox(4270, g - 225, 290, 56))         # Waterfall rock shelf
    add_plat(RectBox(4180, g - 435, 320, 58))         # Waterfall source cliff
    add_plat(RectBox(4540, g - 345, 290, 52))         # Forest cliff overlook
    add_plat(RectBox(4640, g - 200, 210, 52))         # East bluff stone plateau
    add_plat(RectBox(4860, g - 170, 250, 54))         # East crag rock ledge
    add_plat(RectBox(4820, g - 485, 270, 50))         # East mountain peak

    # Natural rocky outcrop cover across the ground paths
    outcrop_spots = [
        (330, g),
        (760, g),
        (2690, g - 18),
        (3580, g - 18),
        (4920, g - 12),
    ]
    for ox, oy in outcrop_spots:
        add_plat(RectBox(ox - 42, oy - 42, 84, 42))

    # Visual Waterfalls (x, y_top, width, y_bottom) & Rivers (x, y, width, height)
    waterfalls = [
        (1535, g - 305, 96, g + 34),
        (4305, g - 385, 108, g + 28),
    ]
    rivers = [
        (1340, g + 6, 1140, 32),
        (3980, g + 4, 620, 28),
    ]

    # Non-colliding natural Kerala flora & boulders: (kind, x, y, variant)
    decorations: List[Tuple[str, float, float, int]] = [
        # Zone 1
        ("coconut", 95, g, 0),
        ("banana", 240, g, 0),
        ("bush", 160, g, 0),
        ("bush", 475, g, 1),
        ("rock", 585, g, 0),
        ("coconut", 895, g, 1),
        ("banana", 985, g, 1),
        ("bush", 1160, g, 0),
        ("bush", 1270, g, 1),
        ("coconut", 560, g - 285, 2),
        # Zone 2
        ("rock", 1590, g - 24, 0),
        ("rock", 2060, g - 28, 1),
        ("bush", 2005, g - 310, 0),
        ("coconut", 1715, g - 355, 2),
        ("bush", 1630, g - 355, 0),
        ("banana", 2060, g - 470, 0),
        ("rock", 1485, g - 575, 0),
        # Zone 3
        ("coconut", 2520, g - 18, 1),
        ("banana", 2635, g - 18, 1),
        ("bush", 2930, g - 18, 1),
        ("rock", 3290, g - 18, 1),
        ("coconut", 3430, g - 18, 0),
        ("banana", 3520, g - 18, 0),
        ("rock", 3710, g - 18, 1),
        ("coconut", 3840, g - 18, 2),
        ("bush", 2840, g - 360, 0),
        ("coconut", 3610, g - 385, 1),
        # Zone 4
        ("rock", 4045, g + 24, 0),
        ("banana", 4635, g - 12, 1),
        ("bush", 4760, g - 12, 0),
        ("coconut", 5060, g - 12, 0),
        ("bush", 5120, g - 12, 1),
        ("coconut", 4320, g - 435, 2),
        ("bush", 4690, g - 345, 0),
        ("rock", 4950, g - 485, 1),
    ]

    spawns = [
        (130, g - 80),
        (575, g - 190),
        (1120, g - 260),
        (1390, g - 210),
        (1820, g - 220),
        (2050, g - 540),
        (2640, g - 90),
        (3160, g - 300),
        (3560, g - 265),
        (4060, g - 215),
        (4740, g - 270),
        (5020, g - 90),
    ]

    pickups = [
        PickupNode(1, "weapon", "deagle", 275, g - 150, respawn_time=10.0),
        PickupNode(2, "weapon", "m4", 565, g - 310, respawn_time=12.0),
        PickupNode(3, "health", "60", 1120, g - 212, respawn_time=14.0),
        PickupNode(4, "jetpack_boost", "60", 960, g - 200, respawn_time=24.0),
        PickupNode(5, "weapon", "shotgun", 1810, g - 172, respawn_time=12.0),
        PickupNode(6, "weapon", "sniper", 1545, g - 600, respawn_time=14.0),
        PickupNode(7, "jetpack_boost", "60", 1900, g - 335, respawn_time=24.0),
        PickupNode(8, "health", "60", 2685, g - 190, respawn_time=14.0),
        PickupNode(9, "weapon", "m4", 3160, g - 252, respawn_time=12.0),
        PickupNode(10, "weapon", "smg", 3585, g - 215, respawn_time=11.0),
        PickupNode(11, "weapon", "sniper", 3170, g - 560, respawn_time=14.0),
        PickupNode(12, "jetpack_boost", "60", 3520, g - 410, respawn_time=24.0),
        PickupNode(13, "weapon", "shotgun", 4070, g - 162, respawn_time=12.0),
        PickupNode(14, "weapon", "rifle", 4685, g - 370, respawn_time=12.0),
        PickupNode(15, "health", "60", 4740, g - 224, respawn_time=14.0),
        PickupNode(16, "weapon", "pistol", 220, g - 440, respawn_time=10.0),
    ]

    return GameMap(
        key="tharavaadu",
        name="THARAVAADU",
        description="Expansive Kerala tropical terrain with rocky cliffs, groves & waterfalls",
        width=w,
        height=h,
        bg_top=(52, 124, 206),
        bg_bottom=(186, 222, 244),
        platform_fill=(92, 80, 64),
        platform_edge=(76, 148, 48),
        accent_color=(255, 168, 54),
        platforms=platforms,
        spawn_points=spawns,
        pickups=pickups,
        decorations=decorations,
        bridge_indices=set(),
        invisible_collision_indices=hidden_indices,
        waterfalls=waterfalls,
        rivers=rivers,
    )


class Camera:
    """Smooth 2D camera with Mini Militia per-gun scope zoom-out and aim look-ahead."""

    def __init__(self, view_w: int = SCREEN_WIDTH, view_h: int = SCREEN_HEIGHT) -> None:
        self.x = 0.0
        self.y = 0.0
        self.view_w = view_w
        self.view_h = view_h
        self.zoom = 1.0
        self.shake_timer = 0.0
        self.shake_intensity = 0.0

    def trigger_shake(self, intensity: float = 6.0, duration: float = 0.16) -> None:
        self.shake_intensity = max(self.shake_intensity, intensity)
        self.shake_timer = max(self.shake_timer, duration)

    def world_view_size(self) -> Tuple[int, int]:
        z = max(0.50, min(1.0, self.zoom))
        return (int(round(self.view_w / z)), int(round(self.view_h / z)))

    def screen_to_world(self, sx: float, sy: float) -> Tuple[float, float]:
        cx, cy = self.offset()
        z = max(0.50, min(1.0, self.zoom))
        return (cx + sx / z, cy + sy / z)

    def update(
        self,
        target_x: float,
        target_y: float,
        map_w: int,
        map_h: int,
        dt: float,
        aim_angle: float = 0.0,
        look_ahead: float = 0.0,
        target_zoom: float = 1.0,
    ) -> None:
        z_goal = max(0.52, min(1.0, target_zoom))
        zoom_lerp = min(1.0, 8.0 * dt)
        self.zoom += (z_goal - self.zoom) * zoom_lerp

        eff_w = self.view_w / max(0.50, self.zoom)
        eff_h = self.view_h / max(0.50, self.zoom)
        lx = math.cos(aim_angle) * look_ahead
        ly = math.sin(aim_angle) * look_ahead

        desired_x = target_x + lx - eff_w * 0.5
        desired_y = target_y + ly - eff_h * 0.5
        desired_x = max(0.0, min(max(0.0, float(map_w) - eff_w), desired_x))
        desired_y = max(0.0, min(max(0.0, float(map_h) - eff_h), desired_y))

        lerp = min(1.0, 9.5 * dt)
        self.x += (desired_x - self.x) * lerp
        self.y += (desired_y - self.y) * lerp

        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            if self.shake_timer <= 0.0:
                self.shake_intensity = 0.0

    def offset(self) -> Tuple[float, float]:
        if self.shake_timer <= 0.0:
            return (self.x, self.y)
        import random
        ox = random.uniform(-self.shake_intensity, self.shake_intensity)
        oy = random.uniform(-self.shake_intensity, self.shake_intensity)
        return (self.x + ox, self.y + oy)

