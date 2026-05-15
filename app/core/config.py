"""
Configuration centralisée via Pydantic Settings.
Lit automatiquement depuis .env et les variables d'environnement.
"""

from __future__ import annotations

from enum import Enum
from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.constants import (
    DEFAULT_COOLDOWN_MINUTES,
    DEFAULT_EMA_PERIOD,
    DEFAULT_EXCHANGE,
    DEFAULT_LEVERAGE,
    DEFAULT_MAX_CONSECUTIVE_LOSSES,
    DEFAULT_MAX_DAILY_TRADES,
    DEFAULT_MAX_DRAWDOWN,
    DEFAULT_MAX_SPREAD_PCT,
    DEFAULT_MIN_VOLUME_MULTIPLIER,
    DEFAULT_PAPER_BALANCE,
    DEFAULT_RISK_PER_TRADE,
    DEFAULT_SL_PCT,
    DEFAULT_SYMBOL,
    DEFAULT_TIMEFRAME,
    DEFAULT_TP_PCT,
    MAX_LEVERAGE,
    MIN_LEVERAGE,
    MODE_PAPER,
    MODE_REAL,
)


class TradingMode(str, Enum):
    """Modes de trading disponibles."""
    PAPER = MODE_PAPER
    REAL = MODE_REAL


class Settings(BaseSettings):
    """
    Configuration principale du bot.

    Toutes les valeurs peuvent être surchargées via :
    - fichier .env
    - variables d'environnement
    - arguments directs (pour les tests)
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ─── Mode ────────────────────────────────────────────────────
    trading_mode: TradingMode = Field(
        default=TradingMode.PAPER,
        description="Mode de trading : PAPER (simulation) ou REAL (réel)",
    )

    # ─── Capital ─────────────────────────────────────────────────
    paper_initial_balance: float = Field(
        default=DEFAULT_PAPER_BALANCE,
        gt=0,
        description="Capital initial pour le paper trading (USDT)",
    )

    # ─── Exchange ─────────────────────────────────────────────────
    exchange_id: str = Field(
        default=DEFAULT_EXCHANGE,
        description="ID de l'exchange CCXT (ex: binance, bybit)",
    )
    api_key: str = Field(default="", description="Clé API (mode réel uniquement)")
    api_secret: str = Field(default="", description="Secret API (mode réel uniquement)")

    # ─── Marché ───────────────────────────────────────────────────
    symbol: str = Field(
        default=DEFAULT_SYMBOL,
        description="Paire tradée (ex: SUI/USDT)",
    )
    timeframe: str = Field(
        default=DEFAULT_TIMEFRAME,
        description="Timeframe des bougies (ex: 15m)",
    )

    # ─── Stratégie ────────────────────────────────────────────────
    ema_period: int = Field(
        default=DEFAULT_EMA_PERIOD,
        gt=1,
        le=200,
        description="Période de l'EMA (ex: 50)",
    )
    take_profit_pct: float = Field(
        default=DEFAULT_TP_PCT,
        gt=0,
        le=100,
        description="Take Profit en % (ex: 3.0)",
    )
    stop_loss_pct: float = Field(
        default=DEFAULT_SL_PCT,
        gt=0,
        le=50,
        description="Stop Loss en % (ex: 1.5)",
    )
    leverage: int = Field(
        default=DEFAULT_LEVERAGE,
        ge=MIN_LEVERAGE,
        le=MAX_LEVERAGE,
        description="Levier (1 à 3)",
    )
    trailing_stop: bool = Field(
        default=False,
        description="Activer le trailing stop",
    )
    trailing_stop_pct: float = Field(
        default=1.0,
        gt=0,
        description="Distance du trailing stop en %",
    )

    # ─── Gestion du risque ────────────────────────────────────────
    max_risk_per_trade_pct: float = Field(
        default=DEFAULT_RISK_PER_TRADE,
        gt=0,
        le=5,
        description="Risque max par trade en % du portefeuille",
    )
    max_daily_trades: int = Field(
        default=DEFAULT_MAX_DAILY_TRADES,
        gt=0,
        le=50,
        description="Nombre max de trades par jour",
    )
    max_consecutive_losses: int = Field(
        default=DEFAULT_MAX_CONSECUTIVE_LOSSES,
        gt=0,
        description="Nombre max de pertes consécutives avant pause",
    )
    max_drawdown_pct: float = Field(
        default=DEFAULT_MAX_DRAWDOWN,
        gt=0,
        le=100,
        description="Drawdown max avant arrêt automatique (%)",
    )
    cooldown_minutes: int = Field(
        default=DEFAULT_COOLDOWN_MINUTES,
        ge=0,
        description="Délai minimum entre deux trades (minutes)",
    )

    # ─── Filtres marché ───────────────────────────────────────────
    min_volume_multiplier: float = Field(
        default=DEFAULT_MIN_VOLUME_MULTIPLIER,
        gt=0,
        description="Le volume doit être X fois supérieur à la moyenne",
    )
    max_spread_pct: float = Field(
        default=DEFAULT_MAX_SPREAD_PCT,
        gt=0,
        description="Spread max autorisé (%)",
    )

    # ─── Régime TREND ─────────────────────────────────────────────
    trend_adx_min: float = Field(default=22.0, ge=0, le=100)
    trend_ema_slope_min: float = Field(default=0.02, ge=0)
    trend_pullback_buffer: float = Field(default=1.003, ge=1.0)
    trend_min_score: int = Field(default=12, ge=0)
    trend_sl_multiplier_factor: float = Field(default=1.0, gt=0)
    trend_rr_factor: float = Field(default=1.0, gt=0)
    max_consecutive_trend_losses: int = Field(default=4, gt=0)
    trend_cooldown: int = Field(default=10, ge=0)

    # ─── Régime RANGE ─────────────────────────────────────────────
    range_adx_max: float = Field(default=14.0, ge=0, le=100)
    range_rsi_buy: float = Field(default=32.0, ge=0, le=100)
    range_rsi_sell: float = Field(default=68.0, ge=0, le=100)
    range_rejection_min: float = Field(default=0.35, ge=0)
    range_min_score: int = Field(default=8, ge=0)
    range_sl_multiplier_factor: float = Field(default=0.75, gt=0)
    range_rr_factor: float = Field(default=0.75, gt=0)
    max_consecutive_range_losses: int = Field(default=2, gt=0)
    range_cooldown: int = Field(default=5, ge=0)

    # ─── Zone NO_TRADE / Chaos ────────────────────────────────────
    no_trade_adx_low: float = Field(default=15.0, ge=0, le=100)
    no_trade_adx_high: float = Field(default=20.0, ge=0, le=100)
    chaos_atr_max: float = Field(default=2.8, ge=0)

    # ─── Logging ──────────────────────────────────────────────────
    log_level: str = Field(default="INFO", description="Niveau de log")
    log_file: str = Field(default="logs/suibot.log", description="Fichier de log")

    # ─── Base de données ─────────────────────────────────────────
    db_path: str = Field(default="data/suibot.db", description="Chemin SQLite")

    # ─── Interface ────────────────────────────────────────────────
    app_title: str = Field(default="SUIBot - Trading Dashboard")
    refresh_interval_seconds: int = Field(default=30, ge=5)

    # ─── Validateurs ─────────────────────────────────────────────

    @field_validator("trading_mode", mode="before")
    @classmethod
    def validate_mode(cls, v: str) -> str:
        """Normalise le mode en majuscules."""
        return str(v).upper()

    @field_validator("symbol")
    @classmethod
    def validate_symbol(cls, v: str) -> str:
        """Vérifie le format de la paire (BASE/QUOTE)."""
        if "/" not in v:
            raise ValueError(f"Symbole invalide '{v}'. Format attendu: BASE/QUOTE (ex: SUI/USDT)")
        return v.upper()

    @model_validator(mode="after")
    def validate_real_mode_requires_keys(self) -> "Settings":
        """En mode réel, les clés API sont obligatoires."""
        if self.trading_mode == TradingMode.REAL:
            if not self.api_key or not self.api_secret:
                raise ValueError(
                    "En mode REAL, API_KEY et API_SECRET sont obligatoires. "
                    "Configurez-les dans votre fichier .env"
                )
        return self

    @model_validator(mode="after")
    def validate_tp_gt_sl(self) -> "Settings":
        """Le TP doit être supérieur au SL."""
        if self.take_profit_pct <= self.stop_loss_pct:
            raise ValueError(
                f"Le Take Profit ({self.take_profit_pct}%) doit être "
                f"supérieur au Stop Loss ({self.stop_loss_pct}%)"
            )
        return self

    # ─── Propriétés utilitaires ───────────────────────────────────

    @property
    def is_paper_mode(self) -> bool:
        """True si le bot est en mode simulation."""
        return self.trading_mode == TradingMode.PAPER

    @property
    def is_real_mode(self) -> bool:
        """True si le bot est en mode réel."""
        return self.trading_mode == TradingMode.REAL

    @property
    def db_path_resolved(self) -> Path:
        """Chemin absolu de la base de données."""
        path = Path(self.db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def log_file_resolved(self) -> Path:
        """Chemin absolu du fichier de log."""
        path = Path(self.log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def risk_reward_ratio(self) -> float:
        """Calcule le ratio risque/récompense."""
        return self.take_profit_pct / self.stop_loss_pct


# ─── Instance globale ────────────────────────────────────────────
_settings: Settings | None = None


def get_settings() -> Settings:
    """Retourne l'instance singleton des settings."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reload_settings(**overrides) -> Settings:
    """Recharge les settings (utile pour les tests ou le changement de config)."""
    global _settings
    _settings = Settings(**overrides)
    return _settings
