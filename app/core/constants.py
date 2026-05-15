"""
Constants globales du projet SUIBot.
Centralise toutes les valeurs fixes pour éviter les magic numbers.
"""

# ─── Paire & exchange ────────────────────────────────────────────
DEFAULT_SYMBOL = "SUI/USDT"
DEFAULT_TIMEFRAME = "15m"
DEFAULT_EXCHANGE = "binance"

# ─── Timeframes disponibles ──────────────────────────────────────
AVAILABLE_TIMEFRAMES = ["1m", "3m", "5m", "15m", "30m", "1h", "4h", "1d"]

# ─── Paramètres stratégie ────────────────────────────────────────
DEFAULT_EMA_PERIOD = 50
DEFAULT_TP_PCT = 3.0
DEFAULT_SL_PCT = 1.5
DEFAULT_LEVERAGE = 1
MIN_LEVERAGE = 1
MAX_LEVERAGE = 3

# ─── Gestion du risque ───────────────────────────────────────────
DEFAULT_RISK_PER_TRADE = 1.0       # % du portefeuille
DEFAULT_MAX_DAILY_TRADES = 5
DEFAULT_MAX_CONSECUTIVE_LOSSES = 3
DEFAULT_MAX_DRAWDOWN = 10.0        # %
DEFAULT_COOLDOWN_MINUTES = 30

# ─── Filtres marché ──────────────────────────────────────────────
DEFAULT_MIN_VOLUME_MULTIPLIER = 1.5  # Volume > 1.5x la moyenne
DEFAULT_MAX_SPREAD_PCT = 0.3         # Spread max 0.3%

# ─── Paper trading ───────────────────────────────────────────────
DEFAULT_PAPER_BALANCE = 100.0       # €/USDT
DEFAULT_TAKER_FEE = 0.001           # 0.1% Binance taker
DEFAULT_MAKER_FEE = 0.001           # 0.1% Binance maker
DEFAULT_SLIPPAGE_PCT = 0.05         # 0.05% slippage simulé

# ─── Interface ───────────────────────────────────────────────────
REFRESH_INTERVAL_SECONDS = 30
MAX_CANDLES_DISPLAY = 200
MAX_TRADES_DISPLAY = 50
MAX_LOG_LINES = 100

# ─── Base de données ─────────────────────────────────────────────
DB_PATH = "data/suibot.db"
LOG_PATH = "logs/suibot.log"

# ─── Couleurs thème (dark mode) ──────────────────────────────────
COLOR_PRIMARY = "#00D4FF"
COLOR_SECONDARY = "#7B61FF"
COLOR_SUCCESS = "#00C896"
COLOR_DANGER = "#FF4560"
COLOR_WARNING = "#FEB019"
COLOR_BG = "#0A0E1A"
COLOR_CARD = "#111827"
COLOR_TEXT = "#E2E8F0"
COLOR_MUTED = "#94A3B8"

# ─── Signaux ─────────────────────────────────────────────────────
SIGNAL_LONG = "LONG"
SIGNAL_SHORT = "SHORT"
SIGNAL_NONE = "NONE"
SIGNAL_CLOSE = "CLOSE"

# ─── Statuts ordres ──────────────────────────────────────────────
ORDER_STATUS_OPEN = "OPEN"
ORDER_STATUS_CLOSED = "CLOSED"
ORDER_STATUS_CANCELLED = "CANCELLED"

# ─── Modes trading ───────────────────────────────────────────────
MODE_PAPER = "PAPER"
MODE_REAL = "REAL"

# ─── OHLCV colonnes ──────────────────────────────────────────────
OHLCV_COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]
