"""Unit tests for weapons, bullets, grenades, player combat, and AI bots."""

from game.enemy import BotAI
from game.map import PickupNode, build_map
from game.player import Player, PlayerInput, apply_pickup_to_player, resolve_melee_targets
from game.weapon import WeaponSlot
from settings import JETPACK_MAX_FUEL, MELEE_DAMAGE


def test_weapon_fire_and_reload():
    slot = WeaponSlot("pistol")
    initial_mag = slot.ammo_in_mag
    assert slot.can_fire() is True
    assert slot.consume_shot() is True
    assert slot.ammo_in_mag == initial_mag - 1

    # Drain magazine to trigger auto-reload
    for _ in range(initial_mag - 1):
        slot.fire_cooldown = 0.0
        slot.consume_shot()
    assert slot.reloading is True

    # Advance past reload time
    completed = slot.update(2.0)
    assert completed is True
    assert slot.reloading is False
    assert slot.ammo_in_mag == initial_mag


def test_player_shooting_damage_and_respawn():
    gmap = build_map("tharavaadu")
    seq = [0]

    def next_id():
        seq[0] += 1
        return seq[0]

    shooter = Player("p1", "Alice", 200, gmap.height - 120)
    shooter.invuln_timer = 0.0
    target = Player("p2", "Bob", 360, gmap.height - 120)
    target.invuln_timer = 0.0

    inp = PlayerInput(aim_angle=0.0, shoot=True)
    bullets, _, events = shooter.update(
        dt=1 / 60,
        inp=inp,
        platforms=gmap.platforms,
        world_w=gmap.width,
        world_h=gmap.height,
        next_bullet_id=next_id,
        next_grenade_id=next_id,
    )
    assert len(bullets) == 1
    assert any(e.startswith("shoot:") for e in events)

    assert target.take_damage(40) is False
    assert target.hp == 60
    assert target.take_damage(70) is True
    assert target.alive is False
    assert target.deaths == 1


def test_bot_ai_generates_valid_input():
    gmap = build_map("tharavaadu")
    p1 = Player("human", "Player", 400, gmap.height - 120)
    bot = Player("bot_1", "[BOT] Viper", 650, gmap.height - 120, is_bot=True)
    ai = BotAI("bot_1")

    inp = ai.decide(bot, [p1, bot], gmap, dt=1 / 60)
    assert -1.0 <= inp.move_dir <= 1.0
    assert isinstance(inp.shoot, bool)


def test_melee_grenade_and_1min_jetpack_powerup():
    gmap = build_map("tharavaadu")
    seq = [0]

    def next_id():
        seq[0] += 1
        return seq[0]

    attacker = Player("p1", "Striker", 300, gmap.height - 120)
    attacker.invuln_timer = 0.0
    victim = Player("p2", "Target", 342, gmap.height - 120)
    victim.invuln_timer = 0.0

    # Melee strike triggers event & deals MELEE_DAMAGE
    _, _, events = attacker.update(
        1 / 60,
        PlayerInput(aim_angle=0.0, melee=True),
        gmap.platforms,
        gmap.width,
        gmap.height,
        next_id,
        next_id,
    )
    assert "melee" in events
    hits = resolve_melee_targets(attacker, [attacker, victim])
    assert len(hits) == 1
    assert victim.hp == victim.max_hp - MELEE_DAMAGE

    # Grenade throw spawns grenade and decrements counter
    start_nades = attacker.grenades
    _, nade, g_events = attacker.update(
        1 / 60,
        PlayerInput(aim_angle=-0.3, throw_grenade=True),
        gmap.platforms,
        gmap.width,
        gmap.height,
        next_id,
        next_id,
    )
    assert nade is not None
    assert "grenade" in g_events
    assert attacker.grenades == start_nades - 1

    # 1-minute unlimited jetpack boost keeps fuel at max even in normal gravity
    boost_node = PickupNode(99, "jetpack_boost", "60", 300, 300)
    assert apply_pickup_to_player(attacker, boost_node) is True
    assert attacker.unlimited_jetpack_timer == 60.0
    for _ in range(120):
        attacker.update(
            1 / 60,
            PlayerInput(jetpack=True),
            gmap.platforms,
            gmap.width,
            gmap.height,
            next_id,
            next_id,
            no_gravity=False,
        )
    assert attacker.jetpack.fuel == JETPACK_MAX_FUEL
    assert attacker.unlimited_jetpack_timer > 57.0

    # New M4 and Desert Eagle gun pickups equip properly
    assert apply_pickup_to_player(attacker, PickupNode(100, "weapon", "m4", 300, 300))
    assert attacker.current_weapon.key == "m4"
    assert apply_pickup_to_player(attacker, PickupNode(101, "weapon", "deagle", 300, 300))
    assert attacker.current_weapon.key == "deagle"

