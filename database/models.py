"""SQLite-backed player account, character profile, and leaderboard storage."""

import hashlib
import json
import os
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from settings import DB_PATH, IMAGES_DIR, JETPACK_PALETTE, SUIT_PALETTE


def _default_avatar_path() -> Optional[str]:
    p = IMAGES_DIR / "porattam_avatar_3d.png"
    return str(p) if p.exists() else None


@dataclass
class PlayerProfile:
    """Active user profile used across menus, customization, and matches."""

    account_id: Optional[int]
    username: str
    is_guest: bool
    suit_color: Tuple[int, int, int] = SUIT_PALETTE[0][1]
    jetpack_color: Tuple[int, int, int] = JETPACK_PALETTE[0][1]
    face_path: Optional[str] = None
    kills: int = 0
    deaths: int = 0
    wins: int = 0
    matches_played: int = 0
    best_score: int = 0


def _hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    if "$" not in stored:
        return False
    salt, expected = stored.split("$", 1)
    candidate = _hash_password(password, salt).split("$", 1)[1]
    return secrets.compare_digest(candidate, expected)


class Database:
    """Manages local SQLite storage for accounts, custom characters, and match stats."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS characters (
                    account_id INTEGER PRIMARY KEY,
                    suit_color TEXT NOT NULL,
                    jetpack_color TEXT NOT NULL,
                    face_path TEXT,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(account_id) REFERENCES accounts(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS stats (
                    account_id INTEGER PRIMARY KEY,
                    matches_played INTEGER NOT NULL DEFAULT 0,
                    wins INTEGER NOT NULL DEFAULT 0,
                    kills INTEGER NOT NULL DEFAULT 0,
                    deaths INTEGER NOT NULL DEFAULT 0,
                    best_score INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY(account_id) REFERENCES accounts(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS match_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    map_key TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    winner_name TEXT NOT NULL,
                    player_kills INTEGER NOT NULL,
                    player_deaths INTEGER NOT NULL,
                    played_at TEXT NOT NULL
                );
                """
            )

    def register_account(self, username: str, password: str) -> Tuple[bool, str, Optional[PlayerProfile]]:
        clean = username.strip()
        if len(clean) < 3 or len(clean) > 18:
            return False, "Username must be 3-18 characters.", None
        if len(password) < 4:
            return False, "Password must be at least 4 characters.", None

        now = datetime.now(timezone.utc).isoformat()
        pw_hash = _hash_password(password)
        try:
            with self._connect() as conn:
                cur = conn.execute(
                    "INSERT INTO accounts (username, password_hash, created_at) VALUES (?, ?, ?)",
                    (clean, pw_hash, now),
                )
                acc_id = cur.lastrowid
                default_face = _default_avatar_path()
                conn.execute(
                    "INSERT INTO characters (account_id, suit_color, jetpack_color, face_path, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (acc_id, json.dumps(SUIT_PALETTE[0][1]), json.dumps(JETPACK_PALETTE[0][1]), default_face, now),
                )
                conn.execute("INSERT INTO stats (account_id) VALUES (?)", (acc_id,))
        except sqlite3.IntegrityError:
            return False, "Username already exists.", None

        return True, "Account created!", self.load_profile(acc_id)

    def login_account(self, username: str, password: str) -> Tuple[bool, str, Optional[PlayerProfile]]:
        clean = username.strip()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, password_hash FROM accounts WHERE LOWER(username) = LOWER(?)",
                (clean,),
            ).fetchone()
        if row is None or not _verify_password(password, row["password_hash"]):
            return False, "Invalid username or password.", None
        return True, "Signed in!", self.load_profile(int(row["id"]))

    def load_profile(self, account_id: int) -> Optional[PlayerProfile]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT a.id, a.username, c.suit_color, c.jetpack_color, c.face_path,
                       s.matches_played, s.wins, s.kills, s.deaths, s.best_score
                FROM accounts a
                LEFT JOIN characters c ON c.account_id = a.id
                LEFT JOIN stats s ON s.account_id = a.id
                WHERE a.id = ?
                """,
                (account_id,),
            ).fetchone()
        if row is None:
            return None

        face_path = row["face_path"]
        if face_path and not Path(face_path).exists():
            face_path = None

        suit = tuple(json.loads(row["suit_color"])) if row["suit_color"] else SUIT_PALETTE[0][1]
        jet = tuple(json.loads(row["jetpack_color"])) if row["jetpack_color"] else JETPACK_PALETTE[0][1]

        return PlayerProfile(
            account_id=int(row["id"]),
            username=str(row["username"]),
            is_guest=False,
            suit_color=(int(suit[0]), int(suit[1]), int(suit[2])),
            jetpack_color=(int(jet[0]), int(jet[1]), int(jet[2])),
            face_path=face_path,
            kills=int(row["kills"] or 0),
            deaths=int(row["deaths"] or 0),
            wins=int(row["wins"] or 0),
            matches_played=int(row["matches_played"] or 0),
            best_score=int(row["best_score"] or 0),
        )

    def create_guest_profile(self, name: str = "Guest") -> PlayerProfile:
        clean = (name or "Guest").strip()[:16] or "Guest"
        return PlayerProfile(account_id=None, username=clean, is_guest=True, face_path=_default_avatar_path())

    def save_character(self, profile: PlayerProfile) -> None:
        if profile.account_id is None:
            return
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO characters (account_id, suit_color, jetpack_color, face_path, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(account_id) DO UPDATE SET
                    suit_color = excluded.suit_color,
                    jetpack_color = excluded.jetpack_color,
                    face_path = excluded.face_path,
                    updated_at = excluded.updated_at
                """,
                (
                    profile.account_id,
                    json.dumps(list(profile.suit_color)),
                    json.dumps(list(profile.jetpack_color)),
                    profile.face_path,
                    now,
                ),
            )

    def remove_face_from_profile(self, profile: PlayerProfile, delete_file: bool = True) -> None:
        from customization.face_upload import delete_face_file

        old_path = profile.face_path
        profile.face_path = None
        self.save_character(profile)
        if delete_file and old_path:
            delete_face_file(old_path)

    def record_match(
        self,
        profile: PlayerProfile,
        map_key: str,
        mode: str,
        winner_name: str,
        kills: int,
        deaths: int,
        score: int,
        won: bool,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO match_history (map_key, mode, winner_name, player_kills, player_deaths, played_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (map_key, mode, winner_name, kills, deaths, now),
            )
            if profile.account_id is not None:
                conn.execute(
                    """
                    UPDATE stats
                    SET matches_played = matches_played + 1,
                        wins = wins + ?,
                        kills = kills + ?,
                        deaths = deaths + ?,
                        best_score = MAX(best_score, ?)
                    WHERE account_id = ?
                    """,
                    (1 if won else 0, kills, deaths, score, profile.account_id),
                )
        profile.matches_played += 1
        profile.wins += 1 if won else 0
        profile.kills += kills
        profile.deaths += deaths
        profile.best_score = max(profile.best_score, score)

    def get_leaderboard(self, limit: int = 10) -> List[Dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT a.username, s.matches_played, s.wins, s.kills, s.deaths, s.best_score
                FROM stats s
                JOIN accounts a ON a.id = s.account_id
                ORDER BY s.wins DESC, s.kills DESC, s.best_score DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_recent_matches(self, limit: int = 8) -> List[Dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT map_key, mode, winner_name, player_kills, player_deaths, played_at
                FROM match_history
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

