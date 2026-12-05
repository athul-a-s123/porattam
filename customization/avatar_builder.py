"""Modular Mini Militia 'Noobie'-style avatar & dress customization engine."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Tuple

from PIL import Image, ImageDraw

from settings import CHARACTERS_DIR, IMAGES_DIR

HEAD_TONES: List[Tuple[str, Tuple[int, int, int]]] = [
    ("Noobie Tan", (222, 188, 160)),
    ("Fair", (244, 206, 178)),
    ("Bronze", (196, 142, 104)),
    ("Deep Brown", (148, 98, 68)),
    ("Olive", (212, 182, 138)),
]

HAIR_STYLES: List[str] = [
    "Army Helmet",
    "Spiky Hair",
    "Commando Wave",
    "Mohawk",
    "Red Bandana",
    "Beret",
    "Buzz Cut",
    "Bald",
]

MUSTACHE_STYLES: List[str] = [
    "None",
    "Classic",
    "Handlebar",
    "Chevron",
    "Pencil",
]

BEARD_STYLES: List[str] = [
    "Noobie Beard",
    "None",
    "Goatee",
    "Chin Strap",
    "Heavy Stubble",
]

EYEWEAR_STYLES: List[str] = [
    "None",
    "Tactical Goggles",
    "Aviator Shades",
    "Cyber Visor",
    "Round Specs",
]

HAIR_COLORS: List[Tuple[str, Tuple[int, int, int]]] = [
    ("Noobie Brown", (78, 52, 34)),
    ("Jet Black", (26, 26, 30)),
    ("Neon Green", (14, 224, 26)),
    ("Blonde", (214, 174, 78)),
    ("Crimson", (168, 42, 44)),
    ("Electric Blue", (42, 148, 232)),
    ("Silver Gray", (176, 184, 196)),
]

# Dress / Uniform presets: (name, jacket_rgb, pants_rgb, camo_pattern)
DRESS_STYLES: List[Tuple[str, Tuple[int, int, int], Tuple[int, int, int], bool]] = [
    ("Noobie Olive + Camo", (96, 112, 68), (82, 96, 56), True),
    ("Tuxedo Suit", (28, 30, 36), (24, 26, 32), False),
    ("Desert Recon", (184, 152, 98), (154, 126, 80), True),
    ("Spec Ops Black", (58, 64, 76), (42, 46, 56), True),
    ("Navy Commando", (54, 108, 178), (44, 62, 96), False),
    ("Crimson Guard", (172, 54, 58), (64, 66, 74), True),
    ("Jungle Ghillie", (64, 122, 56), (46, 84, 42), True),
]

BOOT_COLORS: List[Tuple[str, Tuple[int, int, int]]] = [
    ("Steel Gray", (88, 90, 96)),
    ("Combat Black", (36, 38, 44)),
    ("Crisp White", (236, 238, 244)),
    ("Desert Tan", (142, 112, 74)),
    ("Crimson", (146, 44, 48)),
]

GLOVE_COLORS: List[Tuple[str, Tuple[int, int, int]]] = [
    ("Charcoal", (68, 72, 78)),
    ("Night Black", (34, 36, 42)),
    ("Slate Gray", (128, 134, 144)),
    ("White", (236, 238, 244)),
    ("Olive", (84, 100, 62)),
]

GEAR_STYLES: List[str] = [
    "None",
    "Ammo Bandolier",
    "Combat Straps",
    "Tactical Vest",
    "Heavy Armor",
]


@dataclass
class AvatarStyle:
    head_idx: int = 0        # Noobie Tan
    hair_idx: int = 0        # Army Helmet
    mustache_idx: int = 0    # None (included cleanly in Noobie Beard)
    beard_idx: int = 0       # Noobie Beard
    hair_color_idx: int = 0  # Noobie Brown
    dress_idx: int = 0       # Noobie Olive + Camo
    eyewear_idx: int = 0     # None
    boot_color_idx: int = 0  # Steel Gray
    glove_color_idx: int = 0 # Charcoal
    gear_idx: int = 0        # None

    def to_path(self, username: str) -> Path:
        safe = "".join(c for c in username if c.isalnum() or c in ("_", "-")) or "player"
        return CHARACTERS_DIR / f"{safe}_style.json"

    def save(self, username: str) -> None:
        CHARACTERS_DIR.mkdir(parents=True, exist_ok=True)
        self.to_path(username).write_text(json.dumps(asdict(self)), encoding="utf-8")

    @classmethod
    def load(cls, username: str) -> "AvatarStyle":
        safe = "".join(c for c in username if c.isalnum() or c in ("_", "-")) or "player"
        p = CHARACTERS_DIR / f"{safe}_style.json"
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                return cls(
                    head_idx=int(data.get("head_idx", 0)) % len(HEAD_TONES),
                    hair_idx=int(data.get("hair_idx", 0)) % len(HAIR_STYLES),
                    mustache_idx=int(data.get("mustache_idx", 0)) % len(MUSTACHE_STYLES),
                    beard_idx=int(data.get("beard_idx", 0)) % len(BEARD_STYLES),
                    hair_color_idx=int(data.get("hair_color_idx", 0)) % len(HAIR_COLORS),
                    dress_idx=int(data.get("dress_idx", 0)) % len(DRESS_STYLES),
                    eyewear_idx=int(data.get("eyewear_idx", 0)) % len(EYEWEAR_STYLES),
                    boot_color_idx=int(data.get("boot_color_idx", 0)) % len(BOOT_COLORS),
                    glove_color_idx=int(data.get("glove_color_idx", 0)) % len(GLOVE_COLORS),
                    gear_idx=int(data.get("gear_idx", 0)) % len(GEAR_STYLES),
                )
            except Exception:
                pass
        return cls()


def _shade(rgb: Tuple[int, int, int], f: float) -> Tuple[int, int, int, int]:
    return (
        max(0, min(255, int(rgb[0] * f))),
        max(0, min(255, int(rgb[1] * f))),
        max(0, min(255, int(rgb[2] * f))),
        255,
    )


def draw_mini_militia_head_pil(style: AvatarStyle, size: int = 256) -> Image.Image:
    """Render a crisp Mini Militia 'Noobie'-style cartoon head with bold black outlines."""
    S = size
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    skin = HEAD_TONES[style.head_idx % len(HEAD_TONES)][1]
    hair_col = HAIR_COLORS[style.hair_color_idx % len(HAIR_COLORS)][1]
    hair_hi = _shade(hair_col, 1.32)
    hair_name = HAIR_STYLES[style.hair_idx % len(HAIR_STYLES)]
    stache_name = MUSTACHE_STYLES[style.mustache_idx % len(MUSTACHE_STYLES)]
    beard_name = BEARD_STYLES[style.beard_idx % len(BEARD_STYLES)]
    dress_jacket = DRESS_STYLES[style.dress_idx % len(DRESS_STYLES)][1]

    outline = (18, 18, 22, 255)
    ol_w = max(3, S // 42)

    # 1. Ears + Rounded Mini Militia Head with bold outline
    draw.ellipse((int(S * 0.12), int(S * 0.45), int(S * 0.25), int(S * 0.62)), fill=_shade(skin, 0.90), outline=outline, width=ol_w)
    draw.ellipse((int(S * 0.75), int(S * 0.45), int(S * 0.88), int(S * 0.62)), fill=_shade(skin, 0.85), outline=outline, width=ol_w)
    draw.ellipse((int(S * 0.17), int(S * 0.18), int(S * 0.83), int(S * 0.86)), fill=(*skin, 255), outline=outline, width=ol_w + 1)

    # 2. Beard (drawn over lower jaw before eyes/mouth so teeth & mustache layer cleanly)
    if beard_name == "Noobie Beard":
        # Exact classic Noobie full wraparound beard
        draw.chord((int(S * 0.17), int(S * 0.44), int(S * 0.83), int(S * 0.86)), start=0, end=180, fill=(*hair_col, 255), outline=outline, width=ol_w)
        # Upper cheek cutout so skin under eyes stays clean
        draw.rectangle((int(S * 0.22), int(S * 0.42), int(S * 0.78), int(S * 0.59)), fill=(*skin, 255))
        draw.ellipse((int(S * 0.36), int(S * 0.56), int(S * 0.64), int(S * 0.64)), fill=(*skin, 255))
    elif beard_name == "Goatee":
        draw.ellipse((int(S * 0.38), int(S * 0.63), int(S * 0.62), int(S * 0.86)), fill=(*hair_col, 255), outline=outline, width=ol_w)
    elif beard_name == "Chin Strap":
        draw.arc((int(S * 0.18), int(S * 0.46), int(S * 0.82), int(S * 0.85)), start=12, end=168, fill=(*hair_col, 255), width=max(8, S // 18))
    elif beard_name == "Heavy Stubble":
        stub = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ImageDraw.Draw(stub).chord((int(S * 0.18), int(S * 0.48), int(S * 0.82), int(S * 0.85)), start=5, end=175, fill=(*hair_col, 115))
        ImageDraw.Draw(stub).rectangle((int(S * 0.22), int(S * 0.44), int(S * 0.78), int(S * 0.60)), fill=(0, 0, 0, 0))
        img = Image.alpha_composite(img, stub)
        draw = ImageDraw.Draw(img)

    # 3. Classic Mini Militia Fierce Eyes & Eyebrows
    for side, ex in ((-1, int(S * 0.39)), (1, int(S * 0.61))):
        ew = int(S * 0.085)
        eh = int(S * 0.062)
        ey = int(S * 0.49)
        draw.ellipse((ex - ew, ey - eh, ex + ew, ey + eh), fill=(252, 252, 254, 255), outline=outline, width=max(2, ol_w - 1))
        px = ex + int(side * 2)
        draw.ellipse((px - int(S * 0.025), ey - int(S * 0.025), px + int(S * 0.025), ey + int(S * 0.025)), fill=(22, 20, 20, 255))
        draw.ellipse((px - int(S * 0.014), ey - int(S * 0.018), px, ey - int(S * 0.004)), fill=(255, 255, 255, 240))

    # Heavy angled eyebrows (classic Noobie scowl!)
    draw.polygon(
        [(int(S * 0.27), int(S * 0.40)), (int(S * 0.48), int(S * 0.43)), (int(S * 0.47), int(S * 0.48)), (int(S * 0.26), int(S * 0.45))],
        fill=(*hair_col, 255),
        outline=outline,
    )
    draw.polygon(
        [(int(S * 0.73), int(S * 0.40)), (int(S * 0.52), int(S * 0.43)), (int(S * 0.53), int(S * 0.48)), (int(S * 0.74), int(S * 0.45))],
        fill=(*hair_col, 255),
        outline=outline,
    )

    # 4. Signature Mini Militia Clenched-Teeth Grin
    gx1, gy1, gx2, gy2 = int(S * 0.36), int(S * 0.65), int(S * 0.64), int(S * 0.74)
    draw.rounded_rectangle((gx1, gy1, gx2, gy2), radius=max(4, S // 36), fill=(248, 248, 250, 255), outline=outline, width=max(2, ol_w - 1))
    draw.line([(gx1 + 3, (gy1 + gy2) // 2), (gx2 - 3, (gy1 + gy2) // 2)], fill=(90, 94, 102, 220), width=max(1, S // 110))
    for tx in range(gx1 + max(6, S // 20), gx2 - 4, max(6, S // 18)):
        draw.line([(tx, gy1 + 2), (tx, gy2 - 2)], fill=(120, 124, 132, 180), width=max(1, S // 128))

    # 5. Mustache (layered right above grin)
    my = int(S * 0.625)
    if stache_name == "Classic":
        draw.polygon(
            [(S // 2, my - 4), (int(S * 0.34), my + 4), (int(S * 0.31), my + 16), (S // 2, my + 8), (int(S * 0.69), my + 16), (int(S * 0.66), my + 4)],
            fill=(*hair_col, 255),
            outline=outline,
        )
    elif stache_name == "Handlebar":
        draw.polygon(
            [(S // 2, my - 4), (int(S * 0.33), my + 2), (int(S * 0.27), my + 24), (int(S * 0.34), my + 24), (int(S * 0.40), my + 8), (S // 2, my + 6), (int(S * 0.60), my + 8), (int(S * 0.66), my + 24), (int(S * 0.73), my + 24), (int(S * 0.67), my + 2)],
            fill=(*hair_col, 255),
            outline=outline,
        )
    elif stache_name == "Chevron":
        draw.polygon(
            [(S // 2, my - 6), (int(S * 0.35), my + 10), (int(S * 0.65), my + 10)],
            fill=(*hair_col, 255),
            outline=outline,
        )
    elif stache_name == "Pencil":
        draw.line([(int(S * 0.36), my + 4), (S // 2, my), (int(S * 0.64), my + 4)], fill=(*hair_col, 255), width=max(4, S // 38))

    # 6. Hair / Headgear (on top of head)
    if hair_name == "Army Helmet":
        # Classic Noobie Olive M1 Combat Helmet with bold outline & brim overhang
        helm_col = _shade(dress_jacket, 0.96)
        helm_hi = _shade(dress_jacket, 1.24)
        draw.chord((int(S * 0.13), int(S * 0.11), int(S * 0.87), int(S * 0.66)), start=175, end=365, fill=helm_col, outline=outline, width=ol_w + 1)
        draw.polygon([(int(S * 0.13), int(S * 0.38)), (int(S * 0.24), int(S * 0.38)), (int(S * 0.23), int(S * 0.50)), (int(S * 0.14), int(S * 0.49))], fill=helm_col, outline=outline)
        draw.polygon([(int(S * 0.76), int(S * 0.38)), (int(S * 0.87), int(S * 0.38)), (int(S * 0.86), int(S * 0.49)), (int(S * 0.77), int(S * 0.50))], fill=helm_col, outline=outline)
        draw.arc((int(S * 0.22), int(S * 0.16), int(S * 0.78), int(S * 0.54)), start=195, end=335, fill=helm_hi, width=max(3, S // 42))
        draw.line([(int(S * 0.14), int(S * 0.39)), (int(S * 0.86), int(S * 0.39))], fill=outline, width=ol_w)
    elif hair_name == "Commando Wave":
        draw.chord((int(S * 0.15), int(S * 0.10), int(S * 0.85), int(S * 0.52)), start=180, end=360, fill=(*hair_col, 255), outline=outline, width=ol_w)
        for wx, wy, r in [(0.30, 0.22, 0.10), (0.45, 0.16, 0.12), (0.60, 0.17, 0.11), (0.72, 0.23, 0.09)]:
            draw.ellipse((int(S * (wx - r)), int(S * (wy - r)), int(S * (wx + r)), int(S * (wy + r))), fill=(*hair_col, 255), outline=outline, width=max(2, ol_w - 1))
    elif hair_name == "Spiky Hair":
        spikes = [
            (int(S * 0.17), int(S * 0.38)),
            (int(S * 0.22), int(S * 0.18)),
            (int(S * 0.32), int(S * 0.26)),
            (int(S * 0.41), int(S * 0.08)),
            (int(S * 0.50), int(S * 0.22)),
            (int(S * 0.60), int(S * 0.08)),
            (int(S * 0.69), int(S * 0.26)),
            (int(S * 0.79), int(S * 0.18)),
            (int(S * 0.83), int(S * 0.38)),
        ]
        draw.polygon(spikes, fill=(*hair_col, 255), outline=outline, width=ol_w)
    elif hair_name == "Mohawk":
        draw.polygon([(int(S * 0.42), int(S * 0.06)), (int(S * 0.58), int(S * 0.06)), (int(S * 0.61), int(S * 0.36)), (int(S * 0.39), int(S * 0.36))], fill=(*hair_col, 255), outline=outline, width=ol_w)
        draw.line([(int(S * 0.48), int(S * 0.10)), (int(S * 0.48), int(S * 0.33))], fill=hair_hi, width=max(3, S // 48))
    elif hair_name == "Red Bandana":
        draw.chord((int(S * 0.16), int(S * 0.13), int(S * 0.84), int(S * 0.48)), start=180, end=360, fill=(*hair_col, 255), outline=outline, width=ol_w)
        draw.rounded_rectangle((int(S * 0.15), int(S * 0.28), int(S * 0.85), int(S * 0.39)), radius=6, fill=(198, 42, 42, 255), outline=outline, width=ol_w)
        draw.polygon([(int(S * 0.83), int(S * 0.33)), (int(S * 0.96), int(S * 0.28)), (int(S * 0.93), int(S * 0.39))], fill=(172, 32, 32, 255), outline=outline)
    elif hair_name == "Beret":
        draw.polygon([(int(S * 0.14), int(S * 0.33)), (int(S * 0.30), int(S * 0.12)), (int(S * 0.78), int(S * 0.14)), (int(S * 0.88), int(S * 0.35))], fill=(32, 82, 40, 255), outline=outline, width=ol_w)
        draw.rectangle((int(S * 0.16), int(S * 0.31), int(S * 0.84), int(S * 0.38)), fill=(22, 24, 28, 255), outline=outline)
        draw.ellipse((int(S * 0.62), int(S * 0.18), int(S * 0.72), int(S * 0.28)), fill=(214, 186, 62, 255))
    elif hair_name == "Buzz Cut":
        draw.chord((int(S * 0.17), int(S * 0.16), int(S * 0.83), int(S * 0.46)), start=180, end=360, fill=(*hair_col, 255), outline=outline, width=ol_w)

    # 7. Eyewear / Tactical Goggles & Shades (if selected)
    eye_name = EYEWEAR_STYLES[style.eyewear_idx % len(EYEWEAR_STYLES)]
    ey = int(S * 0.49)
    if eye_name == "Tactical Goggles":
        draw.rectangle((int(S * 0.17), ey - int(S * 0.05), int(S * 0.83), ey + int(S * 0.04)), fill=(32, 36, 42, 255))
        draw.rounded_rectangle((int(S * 0.27), ey - int(S * 0.08), int(S * 0.49), ey + int(S * 0.08)), radius=5, fill=(38, 46, 54, 210), outline=outline, width=ol_w)
        draw.rounded_rectangle((int(S * 0.51), ey - int(S * 0.08), int(S * 0.73), ey + int(S * 0.08)), radius=5, fill=(38, 46, 54, 210), outline=outline, width=ol_w)
        draw.line([(int(S * 0.30), ey - int(S * 0.04)), (int(S * 0.42), ey - int(S * 0.04))], fill=(180, 210, 230, 180), width=2)
        draw.line([(int(S * 0.54), ey - int(S * 0.04)), (int(S * 0.66), ey - int(S * 0.04))], fill=(180, 210, 230, 180), width=2)
    elif eye_name == "Aviator Shades":
        draw.polygon([(int(S * 0.27), ey - int(S * 0.07)), (int(S * 0.49), ey - int(S * 0.07)), (int(S * 0.46), ey + int(S * 0.08)), (int(S * 0.29), ey + int(S * 0.07))], fill=(24, 26, 32, 240), outline=(180, 186, 196, 255))
        draw.polygon([(int(S * 0.51), ey - int(S * 0.07)), (int(S * 0.73), ey - int(S * 0.07)), (int(S * 0.71), ey + int(S * 0.07)), (int(S * 0.54), ey + int(S * 0.08))], fill=(24, 26, 32, 240), outline=(180, 186, 196, 255))
        draw.line([(int(S * 0.47), ey - int(S * 0.05)), (int(S * 0.53), ey - int(S * 0.05))], fill=(180, 186, 196, 255), width=max(2, S // 64))
    elif eye_name == "Cyber Visor":
        draw.rounded_rectangle((int(S * 0.25), ey - int(S * 0.07), int(S * 0.75), ey + int(S * 0.07)), radius=6, fill=(42, 204, 245, 220), outline=outline, width=ol_w)
        draw.line([(int(S * 0.30), ey - int(S * 0.03)), (int(S * 0.70), ey - int(S * 0.03))], fill=(220, 252, 255, 230), width=max(2, S // 64))
    elif eye_name == "Round Specs":
        draw.ellipse((int(S * 0.29), ey - int(S * 0.08), int(S * 0.48), ey + int(S * 0.08)), outline=outline, width=ol_w)
        draw.ellipse((int(S * 0.52), ey - int(S * 0.08), int(S * 0.71), ey + int(S * 0.08)), outline=outline, width=ol_w)
        draw.line([(int(S * 0.48), ey), (int(S * 0.52), ey)], fill=outline, width=ol_w)

    return img


def render_mini_militia_head_png(style: AvatarStyle, username: str, output_size: int = 128) -> Path:
    """Render and save the player's customized Mini Militia head PNG."""
    CHARACTERS_DIR.mkdir(parents=True, exist_ok=True)
    img = draw_mini_militia_head_pil(style, size=256).resize((output_size, output_size), Image.Resampling.LANCZOS)
    safe = "".join(c for c in username if c.isalnum() or c in ("_", "-")) or "player"
    out_path = CHARACTERS_DIR / f"{safe}_mm_head.png"
    img.save(out_path, format="PNG")
    return out_path


def ensure_default_noobie_assets() -> Path:
    """Create the default classic Mini Militia 'Noobie' head & circular UI avatar PNGs."""
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    CHARACTERS_DIR.mkdir(parents=True, exist_ok=True)

    noobie = AvatarStyle()
    head_256 = draw_mini_militia_head_pil(noobie, size=256)
    head_128 = head_256.resize((128, 128), Image.Resampling.LANCZOS)
    head_128.save(IMAGES_DIR / "noobie_head.png", format="PNG")

    # Transparent circular avatar badge (NO blue circle) for Top-Left Profile & Right-Dock AVATAR
    av = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    head_fit = head_256.resize((120, 120), Image.Resampling.LANCZOS)
    av.paste(head_fit, (4, 6), head_fit)

    out_avatar = IMAGES_DIR / "porattam_avatar_3d.png"
    av.save(out_avatar, format="PNG")
    head_128.save(CHARACTERS_DIR / "default_3d_face.png", format="PNG")
    return out_avatar
