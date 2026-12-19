"""SQLite persistence layer for user preferences, saved quotes/history, and FX rate history."""

import asyncio
from contextlib import contextmanager
import json
import logging
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any

from bot.config import DB_PATH, LEGACY_RATE_HISTORY_FILE, SUPPORTED_LANGUAGES

logger = logging.getLogger("logistics-bot.storage")


class Storage:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._lock = asyncio.Lock()
        self._init_db()
        self._import_legacy_rate_history()

    @contextmanager
    def _connect(self):
        parent = os.path.dirname(self.db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS user_prefs (
                    user_id INTEGER PRIMARY KEY,
                    lang TEXT NOT NULL DEFAULT 'en',
                    currency TEXT NOT NULL DEFAULT 'EUR',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS quotes_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    quote_ref TEXT NOT NULL,
                    origin TEXT NOT NULL,
                    destination TEXT NOT NULL,
                    origin_country TEXT NOT NULL,
                    origin_iso2 TEXT NOT NULL,
                    dest_country TEXT NOT NULL DEFAULT '',
                    dest_iso2 TEXT NOT NULL DEFAULT '',
                    distance_km REAL NOT NULL,
                    approx_distance INTEGER NOT NULL DEFAULT 0,
                    weight_kg REAL NOT NULL,
                    equipment TEXT NOT NULL,
                    rate_eur REAL NOT NULL,
                    rate_usd REAL NOT NULL,
                    is_saved INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_quotes_user
                    ON quotes_history (user_id, is_saved DESC, id DESC);

                CREATE TABLE IF NOT EXISTS fx_history (
                    base TEXT NOT NULL,
                    day TEXT NOT NULL,
                    rates_json TEXT NOT NULL,
                    PRIMARY KEY (base, day)
                );
                """
            )
            # Forward-safe schema migration for existing SQLite files
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(quotes_history)").fetchall()}
            if "dest_country" not in cols:
                conn.execute("ALTER TABLE quotes_history ADD COLUMN dest_country TEXT NOT NULL DEFAULT ''")
            if "dest_iso2" not in cols:
                conn.execute("ALTER TABLE quotes_history ADD COLUMN dest_iso2 TEXT NOT NULL DEFAULT ''")
            if "approx_distance" not in cols:
                conn.execute("ALTER TABLE quotes_history ADD COLUMN approx_distance INTEGER NOT NULL DEFAULT 0")

    def _import_legacy_rate_history(self) -> None:
        if not os.path.exists(LEGACY_RATE_HISTORY_FILE):
            return
        try:
            with self._connect() as conn:
                existing = conn.execute("SELECT COUNT(*) FROM fx_history").fetchone()[0]
                if existing > 0:
                    return
                with open(LEGACY_RATE_HISTORY_FILE, "r", encoding="utf-8") as f:
                    legacy = json.load(f)
                for base, days in legacy.items():
                    if not isinstance(days, dict):
                        continue
                    for day, rates in days.items():
                        conn.execute(
                            "INSERT OR IGNORE INTO fx_history (base, day, rates_json) VALUES (?, ?, ?)",
                            (base, day, json.dumps(rates)),
                        )
        except Exception:
            logger.exception("Could not import legacy rate_history.json")

    # --- User Preferences ----------------------------------------------------

    def get_user_prefs(self, user_id: int, tg_lang_code: str | None = None) -> dict[str, str]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT lang, currency FROM user_prefs WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if row:
                return {"lang": row["lang"], "currency": row["currency"]}

        # Auto-detect language from Telegram client on first visit
        detected = "en"
        if tg_lang_code:
            short = tg_lang_code.split("-")[0].lower()
            if short in SUPPORTED_LANGUAGES:
                detected = short

        default_currency = {"pl": "PLN", "uk": "UAH", "ru": "USD"}.get(detected, "EUR")
        self.set_user_prefs(user_id, lang=detected, currency=default_currency)
        return {"lang": detected, "currency": default_currency}

    def set_user_prefs(self, user_id: int, lang: str | None = None, currency: str | None = None) -> dict[str, str]:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT lang, currency FROM user_prefs WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            cur_lang = row["lang"] if row else "en"
            cur_currency = row["currency"] if row else "EUR"

            new_lang = lang if (lang in SUPPORTED_LANGUAGES) else cur_lang
            new_currency = (currency or cur_currency).upper()

            conn.execute(
                """
                INSERT INTO user_prefs (user_id, lang, currency, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    lang = excluded.lang,
                    currency = excluded.currency,
                    updated_at = excluded.updated_at
                """,
                (user_id, new_lang, new_currency, now),
            )
            return {"lang": new_lang, "currency": new_currency}

    # --- Quotes & Saved Lanes History ---------------------------------------

    def add_quote(
        self,
        user_id: int,
        quote_ref: str,
        origin: str,
        destination: str,
        origin_country: str,
        origin_iso2: str,
        distance_km: float,
        weight_kg: float,
        equipment: str,
        rate_eur: float,
        rate_usd: float,
        dest_country: str = "",
        dest_iso2: str = "",
        approx_distance: bool = False,
        is_saved: bool = False,
    ) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO quotes_history (
                    user_id, quote_ref, origin, destination, origin_country, origin_iso2,
                    dest_country, dest_iso2, distance_km, approx_distance, weight_kg,
                    equipment, rate_eur, rate_usd, is_saved, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id, quote_ref, origin, destination, origin_country, origin_iso2,
                    dest_country, dest_iso2, round(distance_km, 1), 1 if approx_distance else 0,
                    round(weight_kg, 1), equipment, round(rate_eur, 2), round(rate_usd, 2),
                    1 if is_saved else 0, now,
                ),
            )
            quote_id = int(cur.lastrowid)

            # Keep last 20 unsaved quotes per user to avoid unbounded growth
            conn.execute(
                """
                DELETE FROM quotes_history
                WHERE user_id = ? AND is_saved = 0
                  AND id NOT IN (
                      SELECT id FROM quotes_history
                      WHERE user_id = ? AND is_saved = 0
                      ORDER BY id DESC LIMIT 20
                  )
                """,
                (user_id, user_id),
            )
            return quote_id

    def update_quote(
        self,
        user_id: int,
        quote_id: int,
        quote_ref: str,
        equipment: str,
        rate_eur: float,
        rate_usd: float,
    ) -> bool:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE quotes_history
                SET quote_ref = ?, equipment = ?, rate_eur = ?, rate_usd = ?, created_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (quote_ref, equipment, round(rate_eur, 2), round(rate_usd, 2), now, quote_id, user_id),
            )
            return cur.rowcount > 0

    def toggle_saved_quote(self, user_id: int, quote_id: int) -> bool | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT is_saved FROM quotes_history WHERE id = ? AND user_id = ?",
                (quote_id, user_id),
            ).fetchone()
            if not row:
                return None
            new_val = 0 if row["is_saved"] else 1
            conn.execute(
                "UPDATE quotes_history SET is_saved = ? WHERE id = ? AND user_id = ?",
                (new_val, quote_id, user_id),
            )
            return bool(new_val)

    def get_quote(self, user_id: int, quote_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM quotes_history WHERE id = ? AND user_id = ?",
                (quote_id, user_id),
            ).fetchone()
            return dict(row) if row else None

    def list_quotes(self, user_id: int, limit: int = 8) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM quotes_history
                WHERE user_id = ?
                ORDER BY is_saved DESC, id DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_quote(self, user_id: int, quote_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM quotes_history WHERE id = ? AND user_id = ?",
                (quote_id, user_id),
            )
            return cur.rowcount > 0

    # --- FX Rate History (for daily % trend) ---------------------------------

    async def update_and_diff_fx(self, base: str, today: str, current: dict[str, float]) -> dict[str, float]:
        async with self._lock:
            trend: dict[str, float] = {}
            with self._connect() as conn:
                prev_row = conn.execute(
                    """
                    SELECT rates_json FROM fx_history
                    WHERE base = ? AND day < ?
                    ORDER BY day DESC LIMIT 1
                    """,
                    (base, today),
                ).fetchone()

                if prev_row:
                    try:
                        previous = json.loads(prev_row["rates_json"])
                        for cur, rate in current.items():
                            prev_val = previous.get(cur)
                            if prev_val:
                                trend[cur] = (rate - prev_val) / prev_val * 100.0
                    except Exception:
                        pass

                conn.execute(
                    """
                    INSERT INTO fx_history (base, day, rates_json)
                    VALUES (?, ?, ?)
                    ON CONFLICT(base, day) DO UPDATE SET rates_json = excluded.rates_json
                    """,
                    (base, today, json.dumps(current)),
                )

                # Keep only last 30 days per base currency
                conn.execute(
                    """
                    DELETE FROM fx_history
                    WHERE base = ? AND day NOT IN (
                        SELECT day FROM fx_history WHERE base = ? ORDER BY day DESC LIMIT 30
                    )
                    """,
                    (base, base),
                )
            return trend


storage = Storage()
