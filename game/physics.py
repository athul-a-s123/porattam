"""Deterministic 2D movement and gravity physics shared by local and server simulations."""

from settings import (
    AIR_ACCEL,
    AIR_MOVE_SPEED,
    GRAVITY,
    GROUND_ACCEL,
    GROUND_FRICTION,
    MAX_FALL_SPEED,
    MOVE_SPEED,
)


def move_toward(current: float, target: float, max_delta: float) -> float:
    """Move a scalar value toward target by at most max_delta."""
    if abs(target - current) <= max_delta:
        return target
    return current + max_delta if target > current else current - max_delta


def apply_horizontal_physics(
    vx: float,
    move_dir: float,
    on_ground: bool,
    dt: float,
) -> float:
    """Compute updated horizontal velocity with acceleration and friction."""
    clamped_dir = max(-1.0, min(1.0, move_dir))
    max_speed = MOVE_SPEED if on_ground else AIR_MOVE_SPEED
    target_vx = clamped_dir * max_speed

    if abs(clamped_dir) > 0.01:
        accel = GROUND_ACCEL if on_ground else AIR_ACCEL
        return move_toward(vx, target_vx, accel * dt)

    friction = GROUND_FRICTION if on_ground else AIR_ACCEL * 0.35
    return move_toward(vx, 0.0, friction * dt)


def apply_vertical_physics(
    vy: float,
    thrust_accel: float,
    max_rise_speed: float,
    dt: float,
    no_gravity: bool = False,
    descend: bool = False,
) -> float:
    """Apply gravity (or zero-gravity float/descend) and jetpack thrust, clamping extremes."""
    if no_gravity:
        if thrust_accel < 0.0:
            vy += thrust_accel * 0.72 * dt
        elif descend:
            vy += abs(max_rise_speed) * 2.8 * dt
        else:
            vy *= max(0.0, 1.0 - 2.8 * dt)
        max_down = abs(max_rise_speed)
        if vy < max_rise_speed:
            vy = max_rise_speed
        elif vy > max_down:
            vy = max_down
        return vy

    vy += (GRAVITY + thrust_accel) * dt
    if thrust_accel < 0.0 and vy < max_rise_speed:
        vy = max_rise_speed
    if vy > MAX_FALL_SPEED:
        vy = MAX_FALL_SPEED
    return vy

