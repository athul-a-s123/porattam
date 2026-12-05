"""Jetpack fuel management, thrust physics, and recharge behavior."""

from settings import (
    JETPACK_BURN_RATE,
    JETPACK_MAX_FUEL,
    JETPACK_RECHARGE_DELAY,
    JETPACK_RECHARGE_RATE,
    JETPACK_THRUST,
)


class Jetpack:
    """Manages jetpack fuel, burn/recharge cycle, and active thrust state."""

    def __init__(self, max_fuel: float = JETPACK_MAX_FUEL) -> None:
        self.max_fuel = float(max_fuel)
        self.fuel = float(max_fuel)
        self.is_thrusting = False
        self.recharge_delay_timer = 0.0

    def reset(self) -> None:
        self.fuel = self.max_fuel
        self.is_thrusting = False
        self.recharge_delay_timer = 0.0

    def update(
        self,
        dt: float,
        thrust_requested: bool,
        on_ground: bool,
        unlimited: bool = False,
    ) -> float:
        """Update fuel & thrust state; return upward thrust acceleration (negative Y)."""
        if unlimited:
            self.fuel = self.max_fuel
            self.recharge_delay_timer = 0.0
            self.is_thrusting = thrust_requested
            return -JETPACK_THRUST if thrust_requested else 0.0

        if thrust_requested and self.fuel > 0.5:
            self.is_thrusting = True
            self.fuel = max(0.0, self.fuel - JETPACK_BURN_RATE * dt)
            self.recharge_delay_timer = JETPACK_RECHARGE_DELAY
            return -JETPACK_THRUST

        self.is_thrusting = False
        remaining_dt = dt
        if self.recharge_delay_timer > 0.0:
            consumed = min(remaining_dt, self.recharge_delay_timer)
            self.recharge_delay_timer -= consumed
            remaining_dt -= consumed

        if remaining_dt > 0.0:
            rate = JETPACK_RECHARGE_RATE * (1.35 if on_ground else 0.75)
            self.fuel = min(self.max_fuel, self.fuel + rate * remaining_dt)
        return 0.0

    @property
    def fuel_ratio(self) -> float:
        return self.fuel / self.max_fuel if self.max_fuel > 0 else 0.0

