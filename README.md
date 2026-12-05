# Poorattam

A Mini Militia-inspired 2D airborne jetpack arena shooter built with **Python**, **Pygame**, **OpenCV + Pillow**, **SQLite**, and **WebSockets**. Put your own face photograph onto your customized soldier, fly with jetpacks across multi-level arenas, battle AI bots locally, or host private multiplayer rooms with friends using room codes.

## Features

- **Accounts & Guest Play**: Create a persistent account (salted PBKDF2 password hashing + stats) or jump straight in as a guest.
- **Real-Face Character Studio**:
  - Upload any photo (PNG/JPG/BMP/WEBP) or capture a webcam snapshot.
  - Automatic OpenCV Haar-cascade face detection with interactive pan & zoom controls.
  - Feathered circular alpha-mask cropping via Pillow (only the cropped avatar PNG is saved; raw photos are not retained).
  - Customize armor suit and jetpack colors, or delete uploaded faces anytime.
- **Jetpack & Movement Physics**: Smooth ground movement, jumping, gravity, AABB platform collisions, and rechargeable jetpack flight with flame particles.
- **Arsenal & Combat**:
  - **M9 Pistol**, **AK-47 Rifle**, **MP5 SMG**, **SPAS-12 Shotgun**, **AWP Rail-Sniper**, and **Frag Grenades**.
  - Ammo magazines, reload timers, weapon & medkit pickups, respawn invulnerability, kill feed, and tactical AI bots.
- **3 Original Maps**: *Outpost Canyon*, *Sky Foundry*, and *Neon Bunker*.
- **Server-Authoritative Multiplayer**:
  - Host a room directly from the in-game menu (embedded WebSocket server) or run a standalone server (`python -m multiplayer.server`).
  - Share the 6-character room code with friends to join the lobby, pick maps, ready up, and battle with synced custom faces.

## Setup & Run

```powershell
# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Install dependencies (if not already installed)
pip install -r requirements.txt

# Launch the game
python main.py
```

### Dedicated Multiplayer Server (Optional)

```powershell
python -m multiplayer.server --host 0.0.0.0 --port 8765
```

## Controls

| Action | Keys / Mouse |
| --- | --- |
| Move Left / Right | `A` / `D` or `Left` / `Right` |
| Jump | `W` / `Up` / `Space` |
| Jetpack Fly | Hold `W` / `Up` / `Space` / `Right-Click` / `Left Shift` |
| Aim & Shoot | Mouse + `Left-Click` |
| Reload | `R` |
| Switch Weapon | `1`, `2`, `Q`, or Mouse Wheel |
| Throw Grenade | `G` or `E` |
| Scoreboard | Hold `Tab` |
| Pause / Leave | `Esc` |

## Run Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```

