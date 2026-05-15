"""
Utilitaires généraux du projet SUIBot.
Fonctions helpers réutilisables dans tout le projet.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd


# ─── Formatage monétaire ─────────────────────────────────────────

def format_usdt(value: float, decimals: int = 2) -> str:
    """
    Formate une valeur en USDT avec le symbole $.

    Args:
        value: Montant à formater
        decimals: Nombre de décimales

    Returns:
        Chaîne formatée (ex: "$123.45")
    """
    return f"${value:,.{decimals}f}"


def format_pct(value: float, decimals: int = 2, with_sign: bool = True) -> str:
    """
    Formate un pourcentage.

    Args:
        value: Valeur en pourcentage
        decimals: Nombre de décimales
        with_sign: Afficher + pour les valeurs positives

    Returns:
        Chaîne formatée (ex: "+3.45%", "-1.50%")
    """
    prefix = "+" if with_sign and value > 0 else ""
    return f"{prefix}{value:.{decimals}f}%"


def format_price(value: float, decimals: int = 4) -> str:
    """Formate un prix crypto avec précision."""
    return f"{value:.{decimals}f}"


def format_quantity(value: float, decimals: int = 4) -> str:
    """Formate une quantité avec précision."""
    return f"{value:.{decimals}f}"


# ─── Calculs financiers ──────────────────────────────────────────

def calculate_pnl(entry_price: float, current_price: float, quantity: float) -> float:
    """
    Calcule le PnL non réalisé d'une position.

    Args:
        entry_price: Prix d'entrée
        current_price: Prix actuel
        quantity: Quantité détenue

    Returns:
        PnL en USDT (positif = profit, négatif = perte)
    """
    return (current_price - entry_price) * quantity


def calculate_pnl_pct(entry_price: float, current_price: float) -> float:
    """
    Calcule le PnL en pourcentage.

    Returns:
        PnL en % (ex: 3.5 pour +3.5%)
    """
    if entry_price == 0:
        return 0.0
    return ((current_price - entry_price) / entry_price) * 100


def calculate_position_size(
    balance: float,
    risk_pct: float,
    entry_price: float,
    stop_loss_pct: float,
    leverage: int = 1,
) -> float:
    """
    Calcule la taille de position basée sur le risque.

    Formule : Risque $ = Balance * Risk% / 100
              Taille = Risque $ / (SL% / 100 * prix d'entrée)

    Args:
        balance: Solde disponible en USDT
        risk_pct: Risque max en % du portefeuille (ex: 1.0)
        entry_price: Prix d'entrée estimé
        stop_loss_pct: Stop loss en % (ex: 1.5)
        leverage: Levier utilisé

    Returns:
        Quantité à acheter (en unités de la paire de base)
    """
    if entry_price <= 0 or stop_loss_pct <= 0:
        return 0.0

    risk_amount = balance * (risk_pct / 100)
    sl_per_unit = entry_price * (stop_loss_pct / 100)

    if sl_per_unit <= 0:
        return 0.0

    quantity = (risk_amount / sl_per_unit) * leverage
    return round(quantity, 6)


def calculate_drawdown(equity_curve: list[float]) -> float:
    """
    Calcule le drawdown maximum d'une courbe d'équité.

    Args:
        equity_curve: Liste de valeurs de portefeuille dans l'ordre chronologique

    Returns:
        Drawdown maximum en % (valeur positive)
    """
    if len(equity_curve) < 2:
        return 0.0

    peak = equity_curve[0]
    max_dd = 0.0

    for value in equity_curve:
        if value > peak:
            peak = value
        if peak > 0:
            dd = (peak - value) / peak * 100
            if dd > max_dd:
                max_dd = dd

    return max_dd


def calculate_sharpe_ratio(
    returns: list[float], risk_free_rate: float = 0.0, periods_per_year: int = 252
) -> float:
    """
    Calcule le ratio de Sharpe annualisé.

    Args:
        returns: Liste des rendements par période
        risk_free_rate: Taux sans risque annualisé
        periods_per_year: Nombre de périodes par an

    Returns:
        Ratio de Sharpe (> 1 est bon, > 2 est excellent)
    """
    if len(returns) < 2:
        return 0.0

    s = pd.Series(returns)
    mean_return = s.mean()
    std_return = s.std()

    if std_return == 0:
        return 0.0

    daily_rf = risk_free_rate / periods_per_year
    sharpe = (mean_return - daily_rf) / std_return * (periods_per_year ** 0.5)
    return round(sharpe, 3)


def calculate_profit_factor(trades: list[dict]) -> float:
    """
    Calcule le profit factor (Gross Profit / Gross Loss).

    Args:
        trades: Liste de trades avec clé 'net_pnl' ou 'gross_pnl'

    Returns:
        Profit Factor (> 1 = profitable, > 1.5 = bon)
    """
    gross_profit = sum(t.get("net_pnl", t.get("pnl", 0)) for t in trades if t.get("net_pnl", t.get("pnl", 0)) > 0)
    gross_loss = abs(sum(t.get("net_pnl", t.get("pnl", 0)) for t in trades if t.get("net_pnl", t.get("pnl", 0)) < 0))

    if gross_loss == 0:
        return float("inf") if gross_profit > 0 else 0.0

    return round(gross_profit / gross_loss, 3)

def calculate_cagr(initial_balance: float, final_balance: float, days: int) -> float:
    """Calcule le taux de croissance annuel composé (CAGR)."""
    if days <= 0 or initial_balance <= 0:
        return 0.0
    years = days / 365.25
    cagr = ((final_balance / initial_balance) ** (1 / years)) - 1
    return round(cagr * 100, 2)

def calculate_calmar_ratio(cagr: float, max_drawdown: float) -> float:
    """Calcule le ratio de Calmar (CAGR / Max Drawdown)."""
    if max_drawdown <= 0:
        return float("inf") if cagr > 0 else 0.0
    return round(cagr / max_drawdown, 2)

def calculate_expectancy(winrate: float, avg_win: float, avg_loss: float) -> float:
    """Calcule l'espérance de gain par trade."""
    wr = winrate / 100
    lr = 1 - wr
    expectancy = (wr * avg_win) - (lr * abs(avg_loss))
    return round(expectancy, 2)


# ─── Temps & timestamps ──────────────────────────────────────────

def now_utc() -> datetime:
    """Retourne l'heure actuelle en UTC."""
    return datetime.now(timezone.utc)


def timestamp_to_dt(ts_ms: int) -> datetime:
    """Convertit un timestamp ms en datetime UTC."""
    return datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc)


def dt_to_timestamp_ms(dt: datetime) -> int:
    """Convertit un datetime en timestamp millisecondes."""
    return int(dt.timestamp() * 1000)


def timeframe_to_seconds(timeframe: str) -> int:
    """
    Convertit un timeframe CCXT en secondes.

    Args:
        timeframe: Ex: "1m", "15m", "1h", "4h", "1d"

    Returns:
        Durée en secondes
    """
    multipliers = {
        "m": 60,
        "h": 3600,
        "d": 86400,
        "w": 604800,
    }
    unit = timeframe[-1].lower()
    amount = int(timeframe[:-1])
    return amount * multipliers.get(unit, 60)


def is_candle_closed(candle_timestamp_ms: int, timeframe: str) -> bool:
    """
    Vérifie si une bougie est définitivement clôturée.

    Cette fonction est CRITIQUE pour éviter les faux signaux.
    On vérifie que l'heure actuelle est bien après la clôture théorique.

    Args:
        candle_timestamp_ms: Timestamp d'ouverture de la bougie (ms)
        timeframe: Timeframe (ex: "15m")

    Returns:
        True si la bougie est clôturée, False sinon
    """
    candle_open = timestamp_to_dt(candle_timestamp_ms)
    candle_duration = timeframe_to_seconds(timeframe)
    candle_close_time = candle_open.timestamp() + candle_duration

    # Marge de sécurité de 1 seconde
    current_time = now_utc().timestamp()
    return current_time > (candle_close_time + 1)


# ─── Validation ──────────────────────────────────────────────────

def clamp(value: float, min_val: float, max_val: float) -> float:
    """Borne une valeur entre min et max."""
    return max(min_val, min(max_val, value))


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Division sécurisée qui retourne default si denominateur == 0."""
    if denominator == 0:
        return default
    return numerator / denominator


# ─── DataFrame helpers ───────────────────────────────────────────

def ohlcv_to_dataframe(ohlcv: list[list]) -> pd.DataFrame:
    """
    Convertit les données OHLCV brutes de CCXT en DataFrame.

    Args:
        ohlcv: Liste [[timestamp, open, high, low, close, volume], ...]

    Returns:
        DataFrame avec colonnes typées et index datetime
    """
    df = pd.DataFrame(
        ohlcv,
        columns=["timestamp", "open", "high", "low", "close", "volume"],
    )
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    df = df.set_index("timestamp")
    df = df.astype(float)
    df = df.sort_index()
    return df
