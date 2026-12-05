"""Tests for SQLite accounts, character persistence, leaderboard, and room management."""

from pathlib import Path

from database.models import Database
from multiplayer.rooms import RoomManager, RoomMember


def test_database_auth_character_and_stats(tmp_path: Path):
    db = Database(db_path=tmp_path / "test_fs.db")

    ok, _, prof = db.register_account("StrikeAce", "pass1234")
    assert ok is True and prof is not None

    ok_dup, _, _ = db.register_account("StrikeAce", "pass1234")
    assert ok_dup is False

    ok_bad, _, _ = db.login_account("StrikeAce", "wrong")
    assert ok_bad is False

    ok_login, _, loaded = db.login_account("StrikeAce", "pass1234")
    assert ok_login is True and loaded is not None

    loaded.suit_color = (188, 62, 68)
    db.save_character(loaded)
    reloaded = db.load_profile(loaded.account_id)
    assert reloaded is not None and reloaded.suit_color == (188, 62, 68)

    db.record_match(reloaded, "tharavaadu", "Local Deathmatch", "StrikeAce", kills=8, deaths=2, score=800, won=True)
    lb = db.get_leaderboard()
    assert len(lb) == 1
    assert lb[0]["username"] == "StrikeAce"
    assert lb[0]["wins"] == 1
    assert lb[0]["kills"] == 8


def test_room_manager_and_simulation():
    mgr = RoomManager()
    host = RoomMember("h1", "Host", (86, 128, 78), (120, 132, 148), ready=True)
    room = mgr.create_room(host, map_key="tharavaadu", no_gravity=True)
    assert len(room.code) == 6
    assert room.no_gravity is True

    guest = RoomMember("g1", "Friend", (56, 118, 204), (232, 118, 34))
    joined, _ = mgr.join_room(room.code, guest)
    assert joined is room
    assert len(room.members) == 2

    room.start_match()
    assert room.state == "playing"
    assert len(room.players) == 2

    room.step(1 / 60)
    snap = room.to_match_snapshot()
    assert snap["code"] == room.code
    assert snap["no_gravity"] is True
    assert len(snap["players"]) == 2

    mgr.leave_room("h1")
    assert room.host_id == "g1"
    mgr.leave_room("g1")
    assert room.code not in mgr.rooms

