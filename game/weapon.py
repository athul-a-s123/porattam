"""Weapon state, magazine/reserve ammo, firing cooldowns, and reload mechanics."""

from typing import Dict

from settings import WEAPONS


class WeaponSlot:
    """Tracks one equipped weapon's ammo, reload progress, and fire cooldown."""

    def __init__(self, weapon_key: str) -> None:
        if weapon_key not in WEAPONS:
            weapon_key = "pistol"
        self.key = weapon_key
        spec = WEAPONS[self.key]
        self.name: str = spec["name"]
        self.mag_size: int = spec["mag_size"]
        self.reserve_max: int = spec["reserve_max"]
        self.ammo_in_mag: int = self.mag_size
        self.reserve_ammo: int = self.reserve_max
        self.fire_cooldown: float = 0.0
        self.reloading: bool = False
        self.reload_timer: float = 0.0

    @property
    def spec(self) -> Dict:
        return WEAPONS[self.key]

    def update(self, dt: float) -> bool:
        """Advance timers; return True if a reload just completed."""
        if self.fire_cooldown > 0.0:
            self.fire_cooldown = max(0.0, self.fire_cooldown - dt)

        if self.reloading:
            self.reload_timer -= dt
            if self.reload_timer <= 0.0:
                self._finish_reload()
                return True
        return False

    def can_fire(self) -> bool:
        return (not self.reloading) and self.fire_cooldown <= 0.0 and self.ammo_in_mag > 0

    def consume_shot(self) -> bool:
        if not self.can_fire():
            return False
        self.ammo_in_mag -= 1
        self.fire_cooldown = self.spec["fire_rate"]
        if self.ammo_in_mag <= 0 and self.reserve_ammo > 0:
            self.start_reload()
        return True

    def start_reload(self) -> bool:
        if self.reloading:
            return False
        if self.ammo_in_mag >= self.mag_size or self.reserve_ammo <= 0:
            return False
        self.reloading = True
        self.reload_timer = self.spec["reload_time"]
        return True

    def _finish_reload(self) -> None:
        self.reloading = False
        self.reload_timer = 0.0
        needed = self.mag_size - self.ammo_in_mag
        if self.key == "pistol":
            self.ammo_in_mag = self.mag_size
            return
        taken = min(needed, self.reserve_ammo)
        self.ammo_in_mag += taken
        self.reserve_ammo -= taken

    def refill(self) -> None:
        self.ammo_in_mag = self.mag_size
        self.reserve_ammo = self.reserve_max
        self.reloading = False
        self.reload_timer = 0.0

