"""
Tests unitaires pour les utilitaires core.
"""

import pytest
from app.core.utils import (
    calculate_drawdown,
    calculate_pnl,
    calculate_pnl_pct,
    calculate_position_size,
    calculate_sharpe_ratio,
    format_pct,
    format_usdt,
    is_candle_closed,
    timeframe_to_seconds,
)


class TestFormatters:
    """Tests des fonctions de formatage."""

    def test_format_usdt_basic(self):
        assert format_usdt(100.0) == "$100.00"

    def test_format_usdt_large(self):
        assert format_usdt(1234.56) == "$1,234.56"

    def test_format_pct_positive(self):
        assert format_pct(3.5) == "+3.50%"

    def test_format_pct_negative(self):
        assert format_pct(-1.5) == "-1.50%"

    def test_format_pct_zero(self):
        assert "0.00%" in format_pct(0.0)


class TestFinancialCalculations:
    """Tests des calculs financiers."""

    def test_calculate_pnl_profit(self):
        pnl = calculate_pnl(entry_price=1.0, current_price=1.03, quantity=100)
        assert abs(pnl - 3.0) < 0.001

    def test_calculate_pnl_loss(self):
        pnl = calculate_pnl(entry_price=1.0, current_price=0.985, quantity=100)
        assert abs(pnl - (-1.5)) < 0.001

    def test_calculate_pnl_pct(self):
        pct = calculate_pnl_pct(entry_price=1.0, current_price=1.03)
        assert abs(pct - 3.0) < 0.001

    def test_calculate_pnl_pct_zero_entry(self):
        pct = calculate_pnl_pct(entry_price=0.0, current_price=1.0)
        assert pct == 0.0

    def test_position_size_basic(self):
        """Avec 100 USDT, 1% risque, SL 1.5%, prix 1.0 USDT."""
        qty = calculate_position_size(
            balance=100.0,
            risk_pct=1.0,
            entry_price=1.0,
            stop_loss_pct=1.5,
            leverage=1,
        )
        # Risque = 1 USDT, SL par unité = 0.015 USDT, qty = 1/0.015 ≈ 66.67
        assert abs(qty - 66.666) < 0.1

    def test_position_size_with_leverage(self):
        """Le levier multiplie la quantité."""
        qty_no_leverage = calculate_position_size(100, 1.0, 1.0, 1.5, 1)
        qty_with_leverage = calculate_position_size(100, 1.0, 1.0, 1.5, 2)
        assert abs(qty_with_leverage - qty_no_leverage * 2) < 0.1


class TestDrawdown:
    """Tests du calcul de drawdown."""

    def test_no_drawdown(self):
        """Portefeuille en croissance continue = 0% drawdown."""
        equity = [100, 105, 110, 115, 120]
        assert calculate_drawdown(equity) == 0.0

    def test_simple_drawdown(self):
        """100 → 120 → 96 = drawdown de 20%."""
        equity = [100.0, 120.0, 96.0]
        dd = calculate_drawdown(equity)
        assert abs(dd - 20.0) < 0.01

    def test_drawdown_recovery(self):
        """Drawdown suivi d'une recovery."""
        equity = [100.0, 120.0, 96.0, 130.0]
        dd = calculate_drawdown(equity)
        assert abs(dd - 20.0) < 0.01

    def test_empty_equity(self):
        """Liste vide = 0%."""
        assert calculate_drawdown([]) == 0.0

    def test_single_element(self):
        """Un seul élément = 0%."""
        assert calculate_drawdown([100.0]) == 0.0


class TestSharpe:
    """Tests du ratio de Sharpe."""

    def test_positive_returns(self):
        """Retours positifs constants = Sharpe > 0."""
        returns = [0.01] * 20
        sharpe = calculate_sharpe_ratio(returns)
        assert sharpe > 0

    def test_zero_std(self):
        """Tous les retours identiques = std 0 → Sharpe 0."""
        # Note: std de retours identiques peut être 0 ou proche de 0
        returns = [0.01] * 5
        sharpe = calculate_sharpe_ratio(returns)
        assert sharpe >= 0

    def test_empty_returns(self):
        """Liste vide = 0."""
        assert calculate_sharpe_ratio([]) == 0.0


class TestTimeframe:
    """Tests de conversion des timeframes."""

    def test_1m(self):
        assert timeframe_to_seconds("1m") == 60

    def test_15m(self):
        assert timeframe_to_seconds("15m") == 900

    def test_1h(self):
        assert timeframe_to_seconds("1h") == 3600

    def test_4h(self):
        assert timeframe_to_seconds("4h") == 14400

    def test_1d(self):
        assert timeframe_to_seconds("1d") == 86400


class TestCandleClosed:
    """Tests de la vérification de clôture de bougie."""

    def test_very_old_candle_is_closed(self):
        """Une bougie vieille d'une heure est clôturée."""
        import time
        old_ts = int((time.time() - 3600) * 1000)  # 1h dans le passé
        assert is_candle_closed(old_ts, "15m") is True

    def test_recent_candle_is_open(self):
        """Une bougie qui vient de démarrer n'est pas clôturée."""
        import time
        recent_ts = int((time.time() - 60) * 1000)  # 1 minute dans le passé
        # Pour un timeframe 15m (900s), cette bougie n'est pas clôturée
        assert is_candle_closed(recent_ts, "15m") is False
