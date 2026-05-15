"""
Couche d'accès à la base de données SQLite.
Gère la persistance de tous les trades et données du portefeuille.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Generator, Any

from loguru import logger

from app.core.constants import DB_PATH


# ─── Schéma SQL ──────────────────────────────────────────────────

CREATE_TRADES_TABLE = """
CREATE TABLE IF NOT EXISTS trades (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    mode            TEXT NOT NULL,           -- PAPER ou REAL
    symbol          TEXT NOT NULL,           -- Ex: SUI/USDT
    side            TEXT NOT NULL,           -- LONG ou SHORT
    entry_price     REAL NOT NULL,
    exit_price      REAL,
    quantity        REAL NOT NULL,
    entry_time      TEXT NOT NULL,           -- ISO datetime UTC
    exit_time       TEXT,
    pnl             REAL,                    -- Profit/Loss en USDT
    pnl_pct         REAL,                    -- PnL en %
    fees            REAL DEFAULT 0,          -- Frais totaux
    status          TEXT DEFAULT 'OPEN',     -- OPEN, CLOSED, CANCELLED
    exit_reason     TEXT,                    -- TP, SL, MANUAL, PANIC
    timeframe       TEXT,
    strategy        TEXT DEFAULT 'EMA_PULLBACK',
    extra_data      TEXT                     -- JSON pour données supplémentaires
)
"""

CREATE_EQUITY_TABLE = """
CREATE TABLE IF NOT EXISTS equity_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp   TEXT NOT NULL,
    balance     REAL NOT NULL,
    mode        TEXT NOT NULL
)
"""

CREATE_PORTFOLIO_TABLE = """
CREATE TABLE IF NOT EXISTS portfolio_snapshots (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp       TEXT NOT NULL,
    mode            TEXT NOT NULL,
    balance         REAL NOT NULL,
    total_pnl       REAL DEFAULT 0,
    total_trades    INTEGER DEFAULT 0,
    winning_trades  INTEGER DEFAULT 0
)
"""

CREATE_BACKTEST_TABLE = """
CREATE TABLE IF NOT EXISTS backtests (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at          TEXT NOT NULL,
    symbol          TEXT NOT NULL,
    timeframe       TEXT NOT NULL,
    days            INTEGER NOT NULL,
    total_trades    INTEGER DEFAULT 0,
    winrate         REAL DEFAULT 0,
    profit_factor   REAL DEFAULT 0,
    max_drawdown    REAL DEFAULT 0,
    sharpe_ratio    REAL DEFAULT 0,
    total_roi_pct   REAL DEFAULT 0,
    params          TEXT                     -- JSON paramètres
)
"""

CREATE_PROFILES_TABLE = """
CREATE TABLE IF NOT EXISTS strategy_profiles (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL UNIQUE,
    created_at      TEXT NOT NULL,
    params          TEXT NOT NULL            -- JSON paramètres
)
"""


class Database:
    """
    Couche d'accès aux données SQLite.

    Toutes les opérations de base de données passent par cette classe.
    Utilise des context managers pour garantir la fermeture des connexions.

    Exemple:
        db = Database()
        db.save_trade(trade_dict)
        trades = db.get_trades(mode="PAPER", limit=50)
    """

    def __init__(self, db_path: str | Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _initialize(self) -> None:
        """Crée les tables si elles n'existent pas."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(CREATE_TRADES_TABLE)
            cursor.execute(CREATE_EQUITY_TABLE)
            cursor.execute(CREATE_PORTFOLIO_TABLE)
            cursor.execute(CREATE_BACKTEST_TABLE)
            cursor.execute(CREATE_PROFILES_TABLE)
            conn.commit()
        logger.debug("✅ Base de données initialisée: {}", self.db_path)

    @contextmanager
    def _get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Context manager pour les connexions SQLite."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row  # Accès par nom de colonne
        try:
            yield conn
        except sqlite3.Error as e:
            conn.rollback()
            logger.error("❌ Erreur SQLite: {}", str(e))
            raise
        finally:
            conn.close()

    # ─── Trades ──────────────────────────────────────────────────

    def save_trade(self, trade: dict) -> int:
        """
        Enregistre un nouveau trade en base.

        Args:
            trade: Dictionnaire avec les données du trade

        Returns:
            ID du trade créé
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO trades
                (mode, symbol, side, entry_price, quantity, entry_time,
                 status, timeframe, strategy, extra_data)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    trade.get("mode", "PAPER"),
                    trade.get("symbol", "SUI/USDT"),
                    trade.get("side", "LONG"),
                    trade.get("entry_price", 0.0),
                    trade.get("quantity", 0.0),
                    trade.get("entry_time", datetime.utcnow().isoformat()),
                    trade.get("status", "OPEN"),
                    trade.get("timeframe", "15m"),
                    trade.get("strategy", "EMA_PULLBACK"),
                    json.dumps(trade.get("extra_data", {})),
                ),
            )
            conn.commit()
            trade_id = cursor.lastrowid
            logger.info("💾 Trade #{} sauvegardé | {} {} @ {:.4f}",
                       trade_id, trade.get("side"), trade.get("symbol"), trade.get("entry_price", 0))
            return trade_id

    def close_trade(self, trade_id: int, exit_data: dict) -> None:
        """
        Clôture un trade existant.

        Args:
            trade_id: ID du trade à clôturer
            exit_data: Dict avec exit_price, pnl, pnl_pct, exit_reason, fees
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE trades SET
                    exit_price = ?,
                    exit_time = ?,
                    pnl = ?,
                    pnl_pct = ?,
                    fees = ?,
                    status = 'CLOSED',
                    exit_reason = ?
                WHERE id = ?
                """,
                (
                    exit_data.get("exit_price", 0.0),
                    exit_data.get("exit_time", datetime.utcnow().isoformat()),
                    exit_data.get("pnl", 0.0),
                    exit_data.get("pnl_pct", 0.0),
                    exit_data.get("fees", 0.0),
                    exit_data.get("exit_reason", "MANUAL"),
                    trade_id,
                ),
            )
            conn.commit()
            pnl = exit_data.get("pnl", 0)
            emoji = "✅" if pnl >= 0 else "❌"
            logger.info("{} Trade #{} clôturé | PnL: {:.2f} USDT ({})",
                       emoji, trade_id, pnl, exit_data.get("exit_reason"))

    def get_trades(
        self,
        mode: str = "PAPER",
        status: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        """
        Récupère les trades depuis la base.

        Args:
            mode: Filtrer par mode (PAPER/REAL)
            status: Filtrer par statut (OPEN/CLOSED/CANCELLED)
            limit: Nombre max de résultats

        Returns:
            Liste de dicts de trades
        """
        query = "SELECT * FROM trades WHERE mode = ?"
        params: list[Any] = [mode]

        if status:
            query += " AND status = ?"
            params.append(status)

        query += " ORDER BY entry_time DESC LIMIT ?"
        params.append(limit)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def get_open_trade(self, mode: str = "PAPER") -> dict | None:
        """
        Retourne le trade ouvert actuel (s'il existe).

        Returns:
            Dict du trade ou None
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM trades WHERE mode = ? AND status = 'OPEN' ORDER BY entry_time DESC LIMIT 1",
                (mode,),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    # ─── Equity ──────────────────────────────────────────────────

    def save_equity_point(self, balance: float, mode: str = "PAPER") -> None:
        """Enregistre un point de la courbe d'équité."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO equity_history (timestamp, balance, mode) VALUES (?, ?, ?)",
                (datetime.utcnow().isoformat(), balance, mode),
            )
            conn.commit()

    def get_equity_history(self, mode: str = "PAPER", limit: int = 500) -> list[dict]:
        """Récupère l'historique de l'équité."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM equity_history WHERE mode = ? ORDER BY timestamp DESC LIMIT ?",
                (mode, limit),
            )
            rows = cursor.fetchall()
            return list(reversed([dict(row) for row in rows]))

    # ─── Statistiques ────────────────────────────────────────────

    def get_stats(self, mode: str = "PAPER") -> dict:
        """
        Calcule les statistiques globales.

        Returns:
            Dict avec winrate, total_pnl, nb_trades, etc.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT
                    COUNT(*) as total_trades,
                    SUM(CASE WHEN pnl > 0 THEN 1 ELSE 0 END) as winning_trades,
                    SUM(CASE WHEN pnl < 0 THEN 1 ELSE 0 END) as losing_trades,
                    SUM(pnl) as total_pnl,
                    SUM(fees) as total_fees,
                    MAX(pnl) as best_trade,
                    MIN(pnl) as worst_trade,
                    AVG(pnl) as avg_pnl
                FROM trades
                WHERE mode = ? AND status = 'CLOSED'
                """,
                (mode,),
            )
            row = cursor.fetchone()
            stats = dict(row) if row else {}

            # Calcul winrate
            total = stats.get("total_trades", 0)
            winning = stats.get("winning_trades", 0)
            stats["winrate"] = (winning / total * 100) if total > 0 else 0.0

            return stats

    def get_daily_pnl(self, mode: str = "PAPER") -> float:
        """Retourne le PnL du jour en cours."""
        today = datetime.utcnow().date().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT COALESCE(SUM(pnl), 0)
                FROM trades
                WHERE mode = ? AND status = 'CLOSED'
                AND DATE(exit_time) = ?
                """,
                (mode, today),
            )
            result = cursor.fetchone()
            return float(result[0]) if result else 0.0

    def get_daily_trade_count(self, mode: str = "PAPER") -> int:
        """Retourne le nombre de trades du jour."""
        today = datetime.utcnow().date().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM trades
                WHERE mode = ? AND DATE(entry_time) = ?
                """,
                (mode, today),
            )
            result = cursor.fetchone()
            return int(result[0]) if result else 0

    def get_consecutive_losses(self, mode: str = "PAPER") -> int:
        """Compte les pertes consécutives récentes."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT pnl FROM trades
                WHERE mode = ? AND status = 'CLOSED'
                ORDER BY exit_time DESC
                LIMIT 10
                """,
                (mode,),
            )
            rows = cursor.fetchall()
            count = 0
            for row in rows:
                pnl = row[0] or 0
                if pnl < 0:
                    count += 1
                else:
                    break
            return count

    # ─── Backtests ───────────────────────────────────────────────

    def save_backtest(self, result: dict) -> int:
        """Enregistre les résultats d'un backtest."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO backtests
                (run_at, symbol, timeframe, days, total_trades, winrate,
                 profit_factor, max_drawdown, sharpe_ratio, total_roi_pct, params)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.utcnow().isoformat(),
                    result.get("symbol", "SUI/USDT"),
                    result.get("timeframe", "15m"),
                    result.get("days", 30),
                    result.get("total_trades", 0),
                    result.get("winrate", 0.0),
                    result.get("profit_factor", 0.0),
                    result.get("max_drawdown", 0.0),
                    result.get("sharpe_ratio", 0.0),
                    result.get("total_roi_pct", 0.0),
                    json.dumps(result.get("params", {})),
                ),
            )
            conn.commit()
            return cursor.lastrowid

    def get_backtests(self, limit: int = 10) -> list[dict]:
        """Récupère l'historique des backtests."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM backtests ORDER BY run_at DESC LIMIT ?",
                (limit,),
            )
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    # ─── Réinitialisation ────────────────────────────────────────

    def reset_paper_data(self) -> None:
        """
        Réinitialise toutes les données du paper trading.
        NE supprime PAS les données réelles.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM trades WHERE mode = 'PAPER'")
            cursor.execute("DELETE FROM equity_history WHERE mode = 'PAPER'")
            cursor.execute("DELETE FROM portfolio_snapshots WHERE mode = 'PAPER'")
            conn.commit()
            logger.warning("🔄 Données paper trading réinitialisées")
    # ─── Stratégie Profils ────────────────────────────────────────

    def save_profile(self, name: str, params: dict) -> bool:
        """Enregistre ou met à jour un profil de configuration."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            now = datetime.utcnow().isoformat()
            params_json = json.dumps(params)
            try:
                cursor.execute(
                    """
                    INSERT INTO strategy_profiles (name, created_at, params)
                    VALUES (?, ?, ?)
                    ON CONFLICT(name) DO UPDATE SET
                        params = excluded.params,
                        created_at = excluded.created_at
                    """,
                    (name, now, params_json)
                )
                conn.commit()
                return True
            except sqlite3.Error as e:
                logger.error("Erreur save_profile: {}", e)
                return False

    def get_profiles(self) -> list[dict]:
        """Récupère tous les profils enregistrés."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM strategy_profiles ORDER BY name ASC")
            rows = cursor.fetchall()
            profiles = []
            for row in rows:
                p = dict(row)
                p["params"] = json.loads(p["params"])
                profiles.append(p)
            return profiles

    def delete_profile(self, name: str) -> bool:
        """Supprime un profil par son nom."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM strategy_profiles WHERE name = ?", (name,))
            conn.commit()
            return cursor.rowcount > 0
