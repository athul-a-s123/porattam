"""End-to-end WebSocket multiplayer server + client integration test."""

import time
import urllib.request

from game.player import PlayerInput
from multiplayer.client import MultiplayerClient, normalize_ws_uri
from multiplayer.server import EmbeddedServer


def test_multiplayer_room_create_join_and_sync():
    srv = EmbeddedServer(host="127.0.0.1", port=0)
    port = srv.start()
    c1 = MultiplayerClient()
    c2 = MultiplayerClient()

    try:
        ok1, msg1 = c1.connect(f"ws://127.0.0.1:{port}")
        ok2, msg2 = c2.connect(f"ws://127.0.0.1:{port}")
        assert ok1, msg1
        assert ok2, msg2

        # Wait briefly for welcome player_id
        deadline = time.time() + 2.0
        while (c1.player_id is None or c2.player_id is None) and time.time() < deadline:
            time.sleep(0.02)
        assert c1.player_id is not None and c2.player_id is not None

        c1.create_room("Alice", (86, 128, 78), (120, 132, 148), "tharavaadu")
        deadline = time.time() + 2.0
        lobby = None
        while time.time() < deadline:
            lobby, _, _ = c1.get_state()
            if lobby:
                break
            time.sleep(0.02)
        assert lobby is not None
        room_code = lobby["code"]

        c2.join_room(room_code, "Bob", (56, 118, 204), (232, 118, 34))
        deadline = time.time() + 2.0
        while time.time() < deadline:
            l2, _, _ = c2.get_state()
            if l2 and len(l2.get("members", [])) == 2:
                break
            time.sleep(0.02)
        l2, _, _ = c2.get_state()
        assert l2 is not None and len(l2["members"]) == 2

        c1.set_mode(True)
        deadline = time.time() + 2.0
        while time.time() < deadline:
            l2, _, _ = c2.get_state()
            if l2 and l2.get("no_gravity") is True:
                break
            time.sleep(0.02)
        l2, _, _ = c2.get_state()
        assert l2 is not None and l2.get("no_gravity") is True

        c1.start_match()
        c2.send_input(PlayerInput(move_dir=1.0, shoot=True))

        deadline = time.time() + 2.0
        snap = None
        while time.time() < deadline:
            _, snap, _ = c2.get_state()
            if snap and snap.get("state") == "playing":
                break
            time.sleep(0.02)
        assert snap is not None
        assert snap["state"] == "playing"
        assert snap["no_gravity"] is True
        assert len(snap["players"]) == 2
    finally:
        c1.disconnect()
        c2.disconnect()
        srv.stop()


def test_cloud_health_check_and_ws_uri_normalization():
    assert normalize_ws_uri("porattam-server.onrender.com") == "wss://porattam-server.onrender.com"
    assert normalize_ws_uri("https://demo.trycloudflare.com/") == "wss://demo.trycloudflare.com"
    assert normalize_ws_uri("192.168.1.25:8765") == "ws://192.168.1.25:8765"
    assert normalize_ws_uri("127.0.0.1:8765") == "ws://127.0.0.1:8765"

    srv = EmbeddedServer(host="127.0.0.1", port=0)
    port = srv.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=2.0) as resp:
            assert resp.status == 200
            body = resp.read().decode("utf-8")
            assert "Porattam" in body
    finally:
        srv.stop()

