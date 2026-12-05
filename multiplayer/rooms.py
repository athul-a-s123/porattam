"""Private room management and server-authoritative match simulation."""

import math
import random
import string
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from game.bullet import Bullet, Grenade
from game.collision import RectBox, segment_intersects_rect
from game.map import GameMap, build_map
from game.player import Player, PlayerInput, apply_pickup_to_player, resolve_melee_targets
from settings import DEFAULT_KILL_LIMIT, DEFAULT_MATCH_TIME, MAX_GRENADES


ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_room_code(existing: Optional[set] = None, length: int = 6) -> str:
    """Generate a unique uppercase alphanumeric room code."""
    existing = existing or set()
    for _ in range(100):
        code = "".join(random.choice(ROOM_CODE_ALPHABET) for _ in range(length))
        if code not in existing:
            return code
    return "".join(random.choice(ROOM_CODE_ALPHABET) for _ in range(length + 2))


@dataclass
class RoomMember:
    player_id: str
    name: str
    suit_color: Tuple[int, int, int]
    jetpack_color: Tuple[int, int, int]
    face_b64: Optional[str] = None
    ready: bool = False
    is_host: bool = False


class GameRoom:
    """Authoritative room holding lobby members and live match simulation."""

    def __init__(
        self,
        code: str,
        host: RoomMember,
        map_key: str = "tharavaadu",
        no_gravity: bool = False,
    ) -> None:
        self.code = code
        self.host_id = host.player_id
        self.map_key = "tharavaadu"
        self.no_gravity = no_gravity
        self.max_players = 8
        self.match_duration = float(DEFAULT_MATCH_TIME)
        self.kill_limit = DEFAULT_KILL_LIMIT
        self.state = "lobby"  # "lobby" | "playing" | "finished"

        self.members: Dict[str, RoomMember] = {host.player_id: host}
        self.inputs: Dict[str, PlayerInput] = {host.player_id: PlayerInput()}
        self.players: Dict[str, Player] = {}

        self.game_map: GameMap = build_map(map_key)
        self.bullets: List[Bullet] = []
        self.grenades: List[Grenade] = []
        self.kill_feed: List[Dict] = []
        self.pending_events: List[Dict] = []
        self.time_remaining = self.match_duration
        self.winner_name: Optional[str] = None
        self._bullet_seq = 1
        self._grenade_seq = 1

    def _next_bullet_id(self) -> int:
        val = self._bullet_seq
        self._bullet_seq += 1
        return val

    def _next_grenade_id(self) -> int:
        val = self._grenade_seq
        self._grenade_seq += 1
        return val

    def add_member(self, member: RoomMember) -> Tuple[bool, str]:
        if len(self.members) >= self.max_players:
            return False, "Room is full."
        self.members[member.player_id] = member
        self.inputs[member.player_id] = PlayerInput()
        if self.state == "playing":
            sx, sy = random.choice(self.game_map.spawn_points)
            p = Player(
                player_id=member.player_id,
                name=member.name,
                x=sx,
                y=sy,
                suit_color=member.suit_color,
                jetpack_color=member.jetpack_color,
            )
            self.players[member.player_id] = p
        return True, "Joined room."

    def remove_member(self, player_id: str) -> None:
        self.members.pop(player_id, None)
        self.inputs.pop(player_id, None)
        self.players.pop(player_id, None)
        if player_id == self.host_id and self.members:
            new_host = next(iter(self.members.values()))
            new_host.is_host = True
            self.host_id = new_host.player_id

    def start_match(self) -> None:
        self.game_map = build_map(self.map_key)
        self.players.clear()
        self.bullets.clear()
        self.grenades.clear()
        self.kill_feed.clear()
        self.pending_events.clear()
        self.time_remaining = self.match_duration
        self.winner_name = None
        self.state = "playing"

        spawns = list(self.game_map.spawn_points)
        random.shuffle(spawns)
        for idx, member in enumerate(self.members.values()):
            sx, sy = spawns[idx % len(spawns)]
            p = Player(
                player_id=member.player_id,
                name=member.name,
                x=sx,
                y=sy,
                suit_color=member.suit_color,
                jetpack_color=member.jetpack_color,
            )
            self.players[member.player_id] = p

    def step(self, dt: float) -> None:
        if self.state != "playing":
            return

        self.time_remaining = max(0.0, self.time_remaining - dt)
        self.game_map.update_pickups(dt)

        # Update players & collect newly fired projectiles
        for pid, player in list(self.players.items()):
            was_alive = player.alive
            inp = self.inputs.get(pid, PlayerInput())
            new_bullets, new_grenade, events = player.update(
                dt=dt,
                inp=inp,
                platforms=self.game_map.platforms,
                world_w=self.game_map.width,
                world_h=self.game_map.height,
                next_bullet_id=self._next_bullet_id,
                next_grenade_id=self._next_grenade_id,
                no_gravity=self.no_gravity,
                unlimited_jetpack=self.no_gravity,
            )
            self.bullets.extend(new_bullets)
            if new_grenade is not None:
                self.grenades.append(new_grenade)

            for ev in events:
                if ev.startswith("shoot:"):
                    self.pending_events.append({"kind": ev, "x": player.box.centerx, "y": player.box.centery})
                elif ev == "melee":
                    self.pending_events.append({"kind": "melee", "x": player.box.centerx, "y": player.box.centery})
                    for hit_target, killed in resolve_melee_targets(player, self.players.values()):
                        self.pending_events.append({"kind": "hit", "x": hit_target.box.centerx, "y": hit_target.box.centery})
                        if killed:
                            self._register_kill(player, hit_target, "melee")
                elif ev == "grenade":
                    self.pending_events.append({"kind": "throw", "x": player.box.centerx, "y": player.box.centery})

            # Respawn check
            if (not was_alive) and (not player.alive) and player.respawn_timer <= 0.0:
                sx, sy = self._choose_safe_spawn(player.id)
                player.spawn(sx, sy)

            # Pickups
            if player.alive:
                for pickup in self.game_map.pickups:
                    if pickup.active and player.box.colliderect(pickup.box()):
                        if apply_pickup_to_player(player, pickup):
                            pickup.cooldown = pickup.respawn_time

        # Update bullets & check hits
        for bullet in self.bullets:
            if not bullet.alive:
                continue
            prev = (bullet.x, bullet.y)
            bullet.update(dt, self.game_map.platforms, self.game_map.width, self.game_map.height)
            end = (bullet.x, bullet.y)
            for target in self.players.values():
                if target.id == bullet.owner_id or not target.alive:
                    continue
                if segment_intersects_rect(prev, end, target.box) is not None:
                    bullet.alive = False
                    killed = target.take_damage(bullet.damage)
                    attacker = self.players.get(bullet.owner_id)
                    if attacker:
                        attacker.damage_dealt += bullet.damage
                    self.pending_events.append({"kind": "hit", "x": target.box.centerx, "y": target.box.centery})
                    if killed:
                        self._register_kill(attacker, target, bullet.weapon_key)
                    break

        self.bullets = [b for b in self.bullets if b.alive]

        # Update grenades & explosions
        for g in self.grenades:
            if g.update(dt, self.game_map.platforms, self.game_map.width, self.game_map.height):
                self._explode_grenade(g)

        self.grenades = [g for g in self.grenades if g.alive]

        # Win condition check
        top_player = max(self.players.values(), key=lambda p: (p.kills, -p.deaths), default=None)
        if self.time_remaining <= 0.0 or (top_player and top_player.kills >= self.kill_limit):
            self.state = "finished"
            self.winner_name = top_player.name if top_player else "Draw"

    def _explode_grenade(self, g: Grenade) -> None:
        self.pending_events.append({"kind": "explosion", "x": g.x, "y": g.y})
        attacker = self.players.get(g.owner_id)
        for target in self.players.values():
            if not target.alive:
                continue
            dist = math.hypot(target.box.centerx - g.x, target.box.centery - g.y)
            if dist <= g.radius:
                falloff = max(0.25, 1.0 - (dist / g.radius) * 0.75)
                dmg = int(g.damage * falloff)
                if target.id == g.owner_id:
                    dmg = int(dmg * 0.5)
                killed = target.take_damage(dmg)
                if attacker and target.id != attacker.id:
                    attacker.damage_dealt += dmg
                if killed:
                    self._register_kill(attacker if target.id != g.owner_id else None, target, "grenade")

    def _register_kill(self, attacker: Optional[Player], victim: Player, weapon_key: str) -> None:
        if attacker is not None:
            attacker.kills += 1
            attacker.score += 100
            attacker.grenades = min(MAX_GRENADES, attacker.grenades + 1)
            msg = f"{attacker.name} eliminated {victim.name} ({weapon_key})"
        else:
            msg = f"{victim.name} blew themselves up"
        self.kill_feed.append({"text": msg, "ttl": 5.0})
        if len(self.kill_feed) > 6:
            self.kill_feed = self.kill_feed[-6:]
        self.pending_events.append({"kind": "kill", "x": victim.box.centerx, "y": victim.box.centery})

    def _choose_safe_spawn(self, player_id: str) -> Tuple[float, float]:
        best_spawn = self.game_map.spawn_points[0]
        best_min_dist = -1.0
        for sx, sy in self.game_map.spawn_points:
            min_d = float("inf")
            for other in self.players.values():
                if other.id == player_id or not other.alive:
                    continue
                d = math.hypot(other.box.centerx - sx, other.box.centery - sy)
                min_d = min(min_d, d)
            if min_d > best_min_dist:
                best_min_dist = min_d
                best_spawn = (sx, sy)
        return best_spawn

    def to_lobby_dict(self) -> Dict:
        return {
            "code": self.code,
            "host_id": self.host_id,
            "map_key": self.map_key,
            "no_gravity": self.no_gravity,
            "state": self.state,
            "members": [
                {
                    "player_id": m.player_id,
                    "name": m.name,
                    "suit_color": list(m.suit_color),
                    "jetpack_color": list(m.jetpack_color),
                    "face_b64": m.face_b64,
                    "ready": m.ready,
                    "is_host": m.is_host,
                }
                for m in self.members.values()
            ],
        }

    def to_match_snapshot(self) -> Dict:
        events = list(self.pending_events)
        self.pending_events.clear()
        return {
            "code": self.code,
            "state": self.state,
            "map_key": self.map_key,
            "no_gravity": self.no_gravity,
            "time_remaining": round(self.time_remaining, 1),
            "winner": self.winner_name,
            "players": [p.to_snapshot() for p in self.players.values()],
            "bullets": [
                {
                    "id": b.id,
                    "x": round(b.x, 1),
                    "y": round(b.y, 1),
                    "vx": round(b.vx, 1),
                    "vy": round(b.vy, 1),
                    "color": list(b.color),
                }
                for b in self.bullets
            ],
            "grenades": [
                {
                    "id": g.id,
                    "x": round(g.x, 1),
                    "y": round(g.y, 1),
                }
                for g in self.grenades
            ],
            "pickups": [
                {
                    "id": pk.id,
                    "active": pk.active,
                }
                for pk in self.game_map.pickups
            ],
            "kill_feed": [k["text"] for k in self.kill_feed],
            "events": events,
        }


class RoomManager:
    """Registry of active multiplayer rooms."""

    def __init__(self) -> None:
        self.rooms: Dict[str, GameRoom] = {}
        self.player_room: Dict[str, str] = {}

    def create_room(
        self,
        host: RoomMember,
        map_key: str = "tharavaadu",
        no_gravity: bool = False,
    ) -> GameRoom:
        self.leave_room(host.player_id)
        code = generate_room_code(set(self.rooms.keys()))
        host.is_host = True
        room = GameRoom(code=code, host=host, map_key=map_key, no_gravity=no_gravity)
        self.rooms[code] = room
        self.player_room[host.player_id] = code
        return room

    def join_room(self, code: str, member: RoomMember) -> Tuple[Optional[GameRoom], str]:
        clean = code.strip().upper()
        room = self.rooms.get(clean)
        if room is None:
            return None, f"Room '{clean}' not found."
        self.leave_room(member.player_id)
        ok, msg = room.add_member(member)
        if not ok:
            return None, msg
        self.player_room[member.player_id] = clean
        return room, msg

    def get_player_room(self, player_id: str) -> Optional[GameRoom]:
        code = self.player_room.get(player_id)
        if not code:
            return None
        return self.rooms.get(code)

    def leave_room(self, player_id: str) -> Optional[GameRoom]:
        code = self.player_room.pop(player_id, None)
        if not code:
            return None
        room = self.rooms.get(code)
        if room is None:
            return None
        room.remove_member(player_id)
        if not room.members:
            self.rooms.pop(code, None)
            return None
        return room

