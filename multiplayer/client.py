"""Background-threaded WebSocket client for non-blocking Pygame multiplayer."""

import asyncio
import base64
import json
import queue
import ssl
import threading
from pathlib import Path
from typing import Dict, Optional, Tuple

import websockets

from game.player import PlayerInput


def normalize_ws_uri(raw: str, default_host_port: str = "127.0.0.1:8765") -> str:
    """Normalize a user-entered host:port or public domain URL into ws:// or wss://."""
    text = (raw or "").strip() or default_host_port
    lower = text.lower()
    if lower.startswith("wss://") or lower.startswith("ws://"):
        return text
    if lower.startswith("https://"):
        return "wss://" + text[8:].rstrip("/")
    if lower.startswith("http://"):
        return "ws://" + text[7:].rstrip("/")
    host_only = text.split("/")[0].split(":")[0].lower()
    is_local = (
        host_only in ("localhost", "127.0.0.1", "0.0.0.0")
        or host_only.startswith("192.168.")
        or host_only.startswith("10.")
        or host_only.startswith("172.")
        or ":" in text
    )
    return f"ws://{text}" if is_local else f"wss://{text.rstrip('/')}"


def _build_tls_context(uri: str) -> Optional[ssl.SSLContext]:
    if not uri.lower().startswith("wss://"):
        return None
    try:
        import certifi  # type: ignore

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def encode_face_b64(face_path: Optional[str]) -> Optional[str]:
    """Read a small cropped PNG face avatar as base64 to share with room peers."""
    if not face_path:
        return None
    try:
        p = Path(face_path)
        if p.exists() and p.stat().st_size <= 250_000:
            return base64.b64encode(p.read_bytes()).decode("ascii")
    except Exception:
        pass
    return None


class MultiplayerClient:
    """Thread-safe client bridging Pygame main loop and async WebSocket connection."""

    def __init__(self) -> None:
        self._out_queue: queue.Queue = queue.Queue()
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._stop = threading.Event()
        self._connected_event = threading.Event()

        self.connected = False
        self.player_id: Optional[str] = None
        self.last_error: Optional[str] = None
        self.lobby_state: Optional[Dict] = None
        self.latest_snapshot: Optional[Dict] = None

    def connect(self, uri: str, timeout: float = 8.0) -> Tuple[bool, str]:
        self.disconnect()
        self._stop.clear()
        self._connected_event.clear()
        self.last_error = None
        self.lobby_state = None
        self.latest_snapshot = None
        self.player_id = None

        self._thread = threading.Thread(target=self._run_thread, args=(uri,), daemon=True)
        self._thread.start()
        if not self._connected_event.wait(timeout=timeout):
            self.disconnect()
            return False, self.last_error or "Connection timed out."
        if not self.connected:
            return False, self.last_error or "Unable to connect."
        return True, "Connected."

    def _run_thread(self, uri: str) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._async_session(uri))
        finally:
            self._loop.close()

    async def _async_session(self, uri: str) -> None:
        try:
            ssl_ctx = _build_tls_context(uri)
            async with websockets.connect(uri, open_timeout=8.0, ssl=ssl_ctx) as ws:
                self.connected = True
                self._connected_event.set()

                async def sender() -> None:
                    while not self._stop.is_set():
                        try:
                            msg = self._out_queue.get_nowait()
                            await ws.send(json.dumps(msg))
                        except queue.Empty:
                            await asyncio.sleep(0.01)

                async def receiver() -> None:
                    async for raw in ws:
                        data = json.loads(raw)
                        mtype = data.get("type")
                        with self._lock:
                            if mtype == "welcome":
                                self.player_id = data.get("player_id")
                            elif mtype == "room_state":
                                self.lobby_state = data.get("room")
                            elif mtype == "match_snapshot":
                                self.latest_snapshot = data.get("snapshot")
                            elif mtype == "error":
                                self.last_error = data.get("message")

                send_task = asyncio.create_task(sender())
                recv_task = asyncio.create_task(receiver())
                done, pending = await asyncio.wait(
                    {send_task, recv_task},
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for task in pending:
                    task.cancel()
        except Exception as exc:
            self.last_error = str(exc)
        finally:
            self.connected = False
            self._connected_event.set()

    def disconnect(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)
        self.connected = False

    def _send(self, payload: Dict) -> None:
        if self.connected:
            self._out_queue.put(payload)

    def create_room(
        self,
        name: str,
        suit_color: Tuple[int, int, int],
        jetpack_color: Tuple[int, int, int],
        map_key: str = "tharavaadu",
        face_path: Optional[str] = None,
        no_gravity: bool = False,
    ) -> None:
        self._send(
            {
                "type": "create_room",
                "name": name,
                "suit_color": list(suit_color),
                "jetpack_color": list(jetpack_color),
                "map_key": map_key,
                "no_gravity": no_gravity,
                "face_b64": encode_face_b64(face_path),
            }
        )

    def join_room(
        self,
        code: str,
        name: str,
        suit_color: Tuple[int, int, int],
        jetpack_color: Tuple[int, int, int],
        face_path: Optional[str] = None,
    ) -> None:
        self._send(
            {
                "type": "join_room",
                "code": code,
                "name": name,
                "suit_color": list(suit_color),
                "jetpack_color": list(jetpack_color),
                "face_b64": encode_face_b64(face_path),
            }
        )

    def set_map(self, map_key: str) -> None:
        self._send({"type": "set_map", "map_key": map_key})

    def set_mode(self, no_gravity: bool) -> None:
        self._send({"type": "set_mode", "no_gravity": no_gravity})

    def set_ready(self, ready: bool) -> None:
        self._send({"type": "ready", "ready": ready})

    def start_match(self) -> None:
        self._send({"type": "start_match"})

    def leave_room(self) -> None:
        self._send({"type": "leave_room"})
        with self._lock:
            self.lobby_state = None
            self.latest_snapshot = None

    def send_input(self, inp: PlayerInput) -> None:
        self._send(
            {
                "type": "input",
                "move_dir": round(inp.move_dir, 2),
                "jump": inp.jump,
                "jetpack": inp.jetpack,
                "descend": inp.descend,
                "aim_angle": round(inp.aim_angle, 3),
                "shoot": inp.shoot,
                "reload": inp.reload,
                "throw_grenade": inp.throw_grenade,
                "melee": inp.melee,
                "switch_weapon": inp.switch_weapon,
            }
        )

    def get_state(self) -> Tuple[Optional[Dict], Optional[Dict], Optional[str]]:
        with self._lock:
            return self.lobby_state, self.latest_snapshot, self.last_error

