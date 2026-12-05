"""Unit tests for physics, platform collisions, and jetpack fuel mechanics."""

from game.collision import RectBox, has_line_of_sight, resolve_x, resolve_y, segment_intersects_rect
from game.jetpack import Jetpack
from game.physics import apply_horizontal_physics, apply_vertical_physics
from settings import JETPACK_MAX_FUEL, MAX_FALL_SPEED


def test_jetpack_burn_and_recharge():
    jp = Jetpack()
    assert jp.fuel == JETPACK_MAX_FUEL

    # Thrust consumes fuel and returns negative (upward) acceleration
    accel = jp.update(0.5, thrust_requested=True, on_ground=False)
    assert accel < 0.0
    assert jp.is_thrusting is True
    assert jp.fuel < JETPACK_MAX_FUEL

    # Release thrust -> recharge delay first, then recharge
    fuel_after_burn = jp.fuel
    accel_off = jp.update(0.2, thrust_requested=False, on_ground=True)
    assert accel_off == 0.0
    assert jp.is_thrusting is False
    assert jp.fuel == fuel_after_burn

    jp.update(1.0, thrust_requested=False, on_ground=True)
    assert jp.fuel > fuel_after_burn


def test_gravity_and_max_fall_speed():
    vy = 0.0
    for _ in range(120):
        vy = apply_vertical_physics(vy, thrust_accel=0.0, max_rise_speed=-420.0, dt=1 / 60)
    assert vy == MAX_FALL_SPEED


def test_horizontal_acceleration_and_friction():
    vx = apply_horizontal_physics(0.0, move_dir=1.0, on_ground=True, dt=0.1)
    assert vx > 0.0
    vx_slowed = apply_horizontal_physics(vx, move_dir=0.0, on_ground=True, dt=0.1)
    assert 0.0 <= vx_slowed < vx


def test_platform_collision_and_line_of_sight():
    floor = RectBox(0, 500, 800, 40)
    wall = RectBox(300, 300, 40, 200)
    platforms = [floor, wall]

    box = RectBox(100, 460, 34, 54)
    vy, on_ground = resolve_y(box, vy=120.0, platforms=platforms, world_height=600.0)
    assert on_ground is True
    assert vy == 0.0
    assert box.bottom == floor.top

    box_wall = RectBox(275, 350, 34, 54)
    vx = resolve_x(box_wall, vx=200.0, platforms=platforms, world_width=800.0)
    assert vx == 0.0
    assert box_wall.right == wall.left

    assert has_line_of_sight((100, 400), (500, 400), platforms) is False
    assert has_line_of_sight((100, 200), (500, 200), platforms) is True
    assert segment_intersects_rect((100, 400), (500, 400), wall) is not None


def test_no_gravity_unlimited_jetpack_and_descend():
    jp = Jetpack()
    for _ in range(180):
        accel = jp.update(1 / 60, thrust_requested=True, on_ground=False, unlimited=True)
        assert accel < 0.0
        assert jp.is_thrusting is True
        assert jp.fuel == JETPACK_MAX_FUEL

    # Hovering with zero thrust in No Gravity produces no downward drift
    vy = apply_vertical_physics(0.0, thrust_accel=0.0, max_rise_speed=-420.0, dt=1 / 60, no_gravity=True)
    assert vy == 0.0

    # Upward thrust rises smoothly
    vy_up = apply_vertical_physics(0.0, thrust_accel=accel, max_rise_speed=-420.0, dt=0.1, no_gravity=True)
    assert vy_up < 0.0

    # Descend control moves downward smoothly
    vy_down = apply_vertical_physics(0.0, thrust_accel=0.0, max_rise_speed=-420.0, dt=0.1, no_gravity=True, descend=True)
    assert vy_down > 0.0

