"""Global settings, constants, modern UI palette, physics tuning, and weapon definitions for Poorattam."""

import os
from pathlib import Path

GAME_TITLE = "Porattam"
GAME_SUBTITLE = "FIGHT • SURVIVE • WIN"
VERSION = "1.2.0"

# Display & Timing
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60

# Paths (use Android private app directory for writable DB & custom avatars when packaged)
BASE_DIR = Path(__file__).resolve().parent
USER_DATA_DIR = Path(os.environ["ANDROID_PRIVATE"]) if os.environ.get("ANDROID_PRIVATE") else BASE_DIR
ASSETS_DIR = BASE_DIR / "assets"
IMAGES_DIR = ASSETS_DIR / "images"
CHARACTERS_DIR = USER_DATA_DIR / "assets" / "characters"
MAPS_DIR = ASSETS_DIR / "maps"
SOUNDS_DIR = ASSETS_DIR / "sounds"
DB_PATH = USER_DATA_DIR / "database" / "facestrike.db"

for _directory in (ASSETS_DIR, IMAGES_DIR, CHARACTERS_DIR, MAPS_DIR, SOUNDS_DIR, DB_PATH.parent):
    _directory.mkdir(parents=True, exist_ok=True)

# Player & Physics Constants
PLAYER_WIDTH = 34
PLAYER_HEIGHT = 54
PLAYER_MAX_HP = 100
RESPAWN_TIME = 3.0
SPAWN_INVULN_TIME = 1.5

GRAVITY = 980.0            # px/s^2
MAX_FALL_SPEED = 720.0     # px/s
MOVE_SPEED = 290.0         # px/s ground horizontal speed
AIR_MOVE_SPEED = 270.0     # px/s air/jetpack horizontal speed
GROUND_ACCEL = 2400.0
AIR_ACCEL = 1400.0
GROUND_FRICTION = 2200.0
JUMP_VELOCITY = -450.0     # px/s upward impulse

# Jetpack Constants
JETPACK_MAX_FUEL = 100.0
JETPACK_THRUST = 1650.0           # px/s^2 upward acceleration
JETPACK_MAX_RISE_SPEED = -420.0   # px/s cap while flying
JETPACK_BURN_RATE = 36.0          # fuel/sec
JETPACK_RECHARGE_RATE = 28.0      # fuel/sec
JETPACK_RECHARGE_DELAY = 0.45     # seconds after releasing thrust

# Grenades & Melee
GRENADE_DAMAGE = 85
GRENADE_RADIUS = 135.0
GRENADE_FUSE = 1.6
GRENADE_SPEED = 620.0
MAX_GRENADES = 3

MELEE_DAMAGE = 55
MELEE_RANGE = 70.0
MELEE_COOLDOWN = 0.52
MELEE_ANIM_DURATION = 0.22
JETPACK_BOOST_DURATION = 60.0     # 1 minute unlimited jetpack powerup

# Match Defaults
DEFAULT_MATCH_TIME = 180   # 3 minutes
DEFAULT_KILL_LIMIT = 15
DEFAULT_BOT_COUNT = 3

# Multiplayer Defaults
DEFAULT_SERVER_HOST = "127.0.0.1"
DEFAULT_SERVER_PORT = 8765
DEFAULT_PUBLIC_SERVER_URL = os.environ.get("PORATTAM_SERVER_URL", f"127.0.0.1:{DEFAULT_SERVER_PORT}")
SERVER_TICK_RATE = 60
SNAPSHOT_RATE = 30

# Porattam Theme Palette (Beveled Tactical Steel + Gold Amber + Jungle Green + Royal Blue)
COLOR_BG = (11, 15, 22)
COLOR_BG_ALT = (18, 24, 34)
COLOR_PANEL = (24, 31, 44)
COLOR_PANEL_LIGHT = (36, 46, 64)
COLOR_PANEL_HOVER = (48, 60, 82)
COLOR_BORDER = (74, 88, 114)
COLOR_HIGHLIGHT = (128, 146, 178)
COLOR_TEXT = (246, 248, 252)
COLOR_TEXT_DIM = (168, 180, 202)
COLOR_ACCENT = (248, 174, 28)       # Porattam combat gold-amber
COLOR_ACCENT_HOVER = (255, 198, 64)
COLOR_CRIMSON = (224, 44, 44)       # Porattam brush red
COLOR_PRIMARY = (42, 128, 214)      # Tactical online blue
COLOR_GREEN = (58, 142, 34)         # Local play jungle green
COLOR_PURPLE = (96, 52, 148)        # Leaderboard royal purple
COLOR_SUCCESS = (62, 214, 122)
COLOR_DANGER = (238, 66, 74)
COLOR_WARNING = (252, 204, 52)

SUIT_PALETTE = [
    ("Noobie Olive", (96, 112, 68)),
    ("Desert Recon", (184, 152, 98)),
    ("Spec Ops Black", (58, 64, 76)),
    ("Navy Commando", (54, 108, 178)),
    ("Crimson Guard", (172, 54, 58)),
    ("Jungle Ghillie", (64, 122, 56)),
]

JETPACK_PALETTE = [
    ("Steel Gray", (120, 132, 148)),
    ("Hazard Orange", (232, 118, 34)),
    ("Gold Alloy", (212, 172, 54)),
    ("Obsidian", (44, 48, 58)),
]

# Weapon Specifications (including Mini Militia per-gun scope zoom & look-ahead)
WEAPONS = {
    "pistol": {
        "name": "M9 Pistol",
        "damage": 18,
        "fire_rate": 0.26,       # seconds between shots
        "mag_size": 12,
        "reserve_max": 999,      # infinite sidearm reserve
        "reload_time": 1.05,
        "bullet_speed": 1000.0,
        "spread": 0.03,
        "pellets": 1,
        "auto": False,
        "range": 950.0,
        "color": (255, 220, 110),
        "length": 18,
        "scope_fov": 0.90,
        "scope_look": 170.0,
        "scope_label": "1.2x",
    },
    "deagle": {
        "name": "Desert Eagle",
        "damage": 38,
        "fire_rate": 0.36,
        "mag_size": 7,
        "reserve_max": 42,
        "reload_time": 1.25,
        "bullet_speed": 1220.0,
        "spread": 0.02,
        "pellets": 1,
        "auto": False,
        "range": 1080.0,
        "color": (255, 210, 86),
        "length": 21,
        "scope_fov": 0.86,
        "scope_look": 215.0,
        "scope_label": "1.4x",
    },
    "m4": {
        "name": "M4A1 Carbine",
        "damage": 17,
        "fire_rate": 0.095,
        "mag_size": 30,
        "reserve_max": 150,
        "reload_time": 1.45,
        "bullet_speed": 1260.0,
        "spread": 0.04,
        "pellets": 1,
        "auto": True,
        "range": 1220.0,
        "color": (120, 218, 255),
        "length": 31,
        "scope_fov": 0.68,
        "scope_look": 380.0,
        "scope_label": "2.2x",
    },
    "rifle": {
        "name": "AK-47 Rifle",
        "damage": 16,
        "fire_rate": 0.11,
        "mag_size": 30,
        "reserve_max": 120,
        "reload_time": 1.65,
        "bullet_speed": 1180.0,
        "spread": 0.06,
        "pellets": 1,
        "auto": True,
        "range": 1150.0,
        "color": (255, 176, 68),
        "length": 30,
        "scope_fov": 0.72,
        "scope_look": 340.0,
        "scope_label": "2.0x",
    },
    "smg": {
        "name": "MP5 / UZI SMG",
        "damage": 11,
        "fire_rate": 0.072,
        "mag_size": 36,
        "reserve_max": 144,
        "reload_time": 1.35,
        "bullet_speed": 1020.0,
        "spread": 0.10,
        "pellets": 1,
        "auto": True,
        "range": 820.0,
        "color": (120, 235, 255),
        "length": 24,
        "scope_fov": 0.82,
        "scope_look": 245.0,
        "scope_label": "1.5x",
    },
    "shotgun": {
        "name": "SPAS-12 Shotgun",
        "damage": 14,
        "fire_rate": 0.68,
        "mag_size": 8,
        "reserve_max": 32,
        "reload_time": 1.8,
        "bullet_speed": 940.0,
        "spread": 0.20,
        "pellets": 6,
        "auto": False,
        "range": 540.0,
        "color": (255, 110, 72),
        "length": 28,
        "scope_fov": 0.88,
        "scope_look": 185.0,
        "scope_label": "1.3x",
    },
    "sniper": {
        "name": "AWP Sniper",
        "damage": 74,
        "fire_rate": 1.1,
        "mag_size": 5,
        "reserve_max": 20,
        "reload_time": 2.1,
        "bullet_speed": 1950.0,
        "spread": 0.004,
        "pellets": 1,
        "auto": False,
        "range": 1750.0,
        "color": (165, 255, 140),
        "length": 36,
        "scope_fov": 0.54,
        "scope_look": 560.0,
        "scope_label": "4.0x",
    },
}

WEAPON_ORDER = ["pistol", "deagle", "m4", "rifle", "smg", "shotgun", "sniper"]

