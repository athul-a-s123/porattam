"""Authoritative WebSocket game server for FaceStrike multiplayer matches."""

import asyncio
from http import HTTPStatus
import json
import os
import threading
import uuid
from typing import Any, Dict, Optional

import websockets

from game.player import PlayerInput
from multiplayer.rooms import RoomManager, RoomMember
from settings import DEFAULT_SERVER_HOST, DEFAULT_SERVER_PORT, SERVER_TICK_RATE, SNAPSHOT_RATE


def _health_check_request(*args: Any) -> Any:
    """Return HTTP 200 OK for cloud health checks (Render/Fly/Koyeb) while allowing WebSocket upgrades."""
    if len(args) == 2 and hasattr(args[0], "respond") and hasattr(args[1], "headers"):
        connection, request = args
        if request.headers.get("Upgrade", "").lower() != "websocket":
            return connection.respond(HTTPStatus.OK, "Porattam Multiplayer Server OK\n")
        return None
    if len(args) == 2 and hasattr(args[1], "get"):
        _, headers = args
        if str(headers.get("Upgrade", "")).lower() != "websocket":
            return HTTPStatus.OK, [], b"Porattam Multiplayer Server OK\n"
    return None


class FaceStrikeServer:
    """Async WebSocket server managing private rooms and 60Hz combat simulation."""

    def __init__(self, host: str = DEFAULT_SERVER_HOST, port: int = DEFAULT_SERVER_PORT) -> None:
        self.host = host
        self.port = port
        self.manager = RoomManager()
        self.clients: Dict[str, WebSocketServerProtocol] = {}
        self._stop_event: Optional[asyncio.Event] = None
        self._server = None

    async def _send(self, ws: Any, payload: Dict) -> None:
        try:
            await ws.send(json.dumps(payload))
        except Exception:
            pass

    async def _broadcast_room_state(self, code: str) -> None:
        room = self.manager.rooms.get(code)
        if room is None:
            return
        msg = json.dumps({"type": "room_state", "room": room.to_lobby_dict()})
        for pid in list(room.members.keys()):
            ws = self.clients.get(pid)
            if ws is not None:
                try:
                    await ws.send(msg)
                except Exception:
                    pass

    async def _broadcast_match_snapshot(self, code: str) -> None:
        room = self.manager.rooms.get(code)
        if room is None:
            return
        msg = json.dumps({"type": "match_snapshot", "snapshot": room.to_match_snapshot()})
        for pid in list(room.members.keys()):
            ws = self.clients.get(pid)
            if ws is not None:
                try:
                    await ws.send(msg)
                except Exception:
                    pass

    async def handle_client(self, ws: Any) -> None:
        player_id = uuid.uuid4().hex[:10]
        self.clients[player_id] = ws
        await self._send(ws, {"type": "welcome", "player_id": player_id})

        try:
            async for raw in ws:
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError:
                    continue

                mtype = data.get("type")

                if mtype == "create_room":
                    member = RoomMember(
                        player_id=player_id,
                        name=str(data.get("name", "Player"))[:16],
                        suit_color=tuple(data.get("suit_color", [86, 128, 78])),
                        jetpack_color=tuple(data.get("jetpack_color", [120, 132, 148])),
                        face_b64=data.get("face_b64"),
                        ready=True,
                        is_host=True,
                    )
                    room = self.manager.create_room(
                        member,
                        map_key=str(data.get("map_key", "tharavaadu")),
                        no_gravity=bool(data.get("no_gravity", False)),
                    )
                    await self._broadcast_room_state(room.code)

                elif mtype == "join_room":
                    code = str(data.get("code", "")).strip().upper()
                    member = RoomMember(
                        player_id=player_id,
                        name=str(data.get("name", "Player"))[:16],
                        suit_color=tuple(data.get("suit_color", [56, 118, 204])),
                        jetpack_color=tuple(data.get("jetpack_color", [120, 132, 148])),
                        face_b64=data.get("face_b64"),
                        ready=False,
                        is_host=False,
                    )
                    room, msg = self.manager.join_room(code, member)
                    if room is None:
                        await self._send(ws, {"type": "error", "message": msg})
                    else:
                        await self._broadcast_room_state(room.code)

                elif mtype == "set_map":
                    room = self.manager.get_player_room(player_id)
                    if room and room.host_id == player_id and room.state == "lobby":
                        room.map_key = "tharavaadu"
                        await self._broadcast_room_state(room.code)

                elif mtype == "set_mode":
                    room = self.manager.get_player_room(player_id)
                    if room and room.host_id == player_id and room.state == "lobby":
                        room.no_gravity = bool(data.get("no_gravity", False))
                        await self._broadcast_room_state(room.code)

                elif mtype == "ready":
                    room = self.manager.get_player_room(player_id)
                    if room and player_id in room.members:
                        room.members[player_id].ready = bool(data.get("ready", True))
                        await self._broadcast_room_state(room.code)

                elif mtype == "start_match":
                    room = self.manager.get_player_room(player_id)
                    if room and room.host_id == player_id:
                        room.start_match()
                        await self._broadcast_room_state(room.code)
                        await self._broadcast_match_snapshot(room.code)

                elif mtype == "input":
                    room = self.manager.get_player_room(player_id)
                    if room and room.state == "playing":
                        room.inputs[player_id] = PlayerInput(
                            move_dir=float(data.get("move_dir", 0.0)),
                            jump=bool(data.get("jump", False)),
                            jetpack=bool(data.get("jetpack", False)),
                            descend=bool(data.get("descend", False)),
                            aim_angle=float(data.get("aim_angle", 0.0)),
                            shoot=bool(data.get("shoot", False)),
                            reload=bool(data.get("reload", False)),
                            throw_grenade=bool(data.get("throw_grenade", False)),
                            melee=bool(data.get("melee", False)),
                            switch_weapon=data.get("switch_weapon"),
                        )

                elif mtype == "leave_room":
                    room = self.manager.leave_room(player_id)
                    if room is not None:
                        await self._broadcast_room_state(room.code)

        except websockets.ConnectionClosed:
            pass
        finally:
            self.clients.pop(player_id, None)
            room = self.manager.leave_room(player_id)
            if room is not None:
                await self._broadcast_room_state(room.code)

    async def _simulation_loop(self) -> None:
        dt = 1.0 / SERVER_TICK_RATE
        snap_interval = 1.0 / SNAPSHOT_RATE
        snap_accum = 0.0
        loop = asyncio.get_running_loop()
        last = loop.time()

        assert self._stop_event is not None
        while not self._stop_event.is_set():
            now = loop.time()
            elapsed = min(0.05, now - last)
            last = now
            snap_accum += elapsed

            for code, room in list(self.manager.rooms.items()):
                if room.state == "playing":
                    room.step(dt)
                    if room.state == "finished":
                        await self._broadcast_match_snapshot(code)
                        await self._broadcast_room_state(code)

            if snap_accum >= snap_interval:
                snap_accum = 0.0
                for code, room in list(self.manager.rooms.items()):
                    if room.state == "playing":
                        await self._broadcast_match_snapshot(code)

            await asyncio.sleep(max(0.002, dt - (loop.time() - now)))

    async def run(self, ready_event: Optional[threading.Event] = None) -> None:
        self._stop_event = asyncio.Event()
        self._server = await websockets.serve(
            self.handle_client,
            self.host,
            self.port,
            process_request=_health_check_request,
        )
        # Update actual port if 0 was passed (useful for tests)
        if self._server.sockets:
            self.port = self._server.sockets[0].getsockname()[1]
        if ready_event is not None:
            ready_event.set()
        try:
            await self._simulation_loop()
        finally:
            self._server.close()
            await self._server.wait_closed()

    def request_stop(self) -> None:
        if self._stop_event is not None:
            self._stop_event.set()


class EmbeddedServer:
    """Runs FaceStrikeServer in a background thread for seamless in-game hosting."""

    def __init__(self, host: str = "0.0.0.0", port: int = DEFAULT_SERVER_PORT) -> None:
        self.server = FaceStrikeServer(host=host, port=port)
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._ready = threading.Event()

    def start(self, timeout: float = 3.0) -> int:
        if self._thread and self._thread.is_alive():
            return self.server.port

        def runner() -> None:
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            try:
                self._loop.run_until_complete(self.server.run(ready_event=self._ready))
            finally:
                self._loop.close()

        self._ready.clear()
        self._thread = threading.Thread(target=runner, daemon=True)
        self._thread.start()
        self._ready.wait(timeout=timeout)
        return self.server.port

    def stop(self) -> None:
        if self._loop and self._thread and self._thread.is_alive():
            self._loop.call_soon_threadsafe(self.server.request_stop)
            self._thread.join(timeout=2.0)


def main() -> None:
    import argparse

    default_port = int(os.environ.get("PORT", DEFAULT_SERVER_PORT))
    parser = argparse.ArgumentParser(description="Porattam Dedicated Multiplayer Server")
    parser.add_argument("--host", default="0.0.0.0", help="Bind address")
    parser.add_argument("--port", type=int, default=default_port, help="WebSocket port")
    args = parser.parse_args()

    srv = FaceStrikeServer(host=args.host, port=args.port)
    print(f"Porattam Server listening on ws://{args.host}:{args.port}")
    try:
        asyncio.run(srv.run())
    except KeyboardInterrupt:
        print("Server stopped.")


if __name__ == "__main__":
    main()
