"""
Tests du Paper Wallet et de la gestion du risque.
"""

import pytest
from unittest.mock import MagicMock, patch

from app.core.config import Settings
from app.trading.paper_wallet import PaperWallet
from app.trading.risk_management import RiskManager


@pytest.fixture
def mock_settings():
    """Settings de test."""
    from unittest.mock import PropertyMock
    settings = MagicMock(spec=Settings)
    settings.paper_initial_balance = 100.0
    settings.symbol = "SUI/USDT"
    settings.timeframe = "15m"
    # Mock nested trading_mode.value
    type(settings).trading_mode = PropertyMock(return_value=MagicMock(value="PAPER"))
    settings.is_paper_mode = True
    settings.stop_loss_pct = 1.5
    settings.take_profit_pct = 3.0
    settings.leverage = 1
    settings.max_risk_per_trade_pct = 1.0
    settings.max_daily_trades = 5
    settings.cooldown_minutes = 30
    settings.max_consecutive_losses = 3
    settings.max_drawdown_pct = 10.0
    settings.min_volume_multiplier = 1.5
    settings.trailing_stop = False
    settings.trailing_stop_pct = 1.0
    return settings


@pytest.fixture
def mock_db():
    """DB mockée."""
    db = MagicMock()
    db.get_open_trade.return_value = None
    db.save_trade.return_value = 1
    db.get_daily_trade_count.return_value = 0
    db.get_consecutive_losses.return_value = 0
    return db


class TestPaperWallet:
    """Tests du portefeuille paper trading."""

    def test_initial_balance(self, mock_settings, mock_db):
        wallet = PaperWallet(mock_settings, mock_db)
        assert wallet.balance == 100.0
        assert wallet.initial_balance == 100.0
        assert wallet.position is None

    def test_open_position_success(self, mock_settings, mock_db):
        wallet = PaperWallet(mock_settings, mock_db)

        pos = wallet.open_position(
            symbol="SUI/USDT",
            side="LONG",
            entry_price=1.0,
            quantity=10.0,
            stop_loss_price=0.985,
            take_profit_price=1.03,
        )

        assert pos is not None
        assert pos.side == "LONG"
        assert pos.quantity == 10.0
        assert wallet.position is not None
        # Balance doit être réduite
        assert wallet.balance < 100.0

    def test_open_position_no_sl_rejected(self, mock_settings, mock_db):
        """Une position sans SL doit être refusée."""
        wallet = PaperWallet(mock_settings, mock_db)

        pos = wallet.open_position(
            symbol="SUI/USDT",
            side="LONG",
            entry_price=1.0,
            quantity=10.0,
            stop_loss_price=0,   # Pas de SL !
            take_profit_price=1.03,
        )

        assert pos is None

    def test_cannot_open_two_positions(self, mock_settings, mock_db):
        """On ne peut pas ouvrir deux positions simultanées."""
        wallet = PaperWallet(mock_settings, mock_db)

        wallet.open_position("SUI/USDT", "LONG", 1.0, 10.0, 0.985, 1.03)
        pos2 = wallet.open_position("SUI/USDT", "LONG", 1.0, 5.0, 0.985, 1.03)

        assert pos2 is None

    def test_close_position_profit(self, mock_settings, mock_db):
        wallet = PaperWallet(mock_settings, mock_db)

        wallet.open_position("SUI/USDT", "LONG", 1.0, 10.0, 0.985, 1.03)
        result = wallet.close_position(exit_price=1.04, reason="TP")

        assert result is not None
        assert result["net_pnl"] > 0

    def test_close_position_loss(self, mock_settings, mock_db):
        wallet = PaperWallet(mock_settings, mock_db)

        wallet.open_position("SUI/USDT", "LONG", 1.0, 10.0, 0.985, 1.03)
        result = wallet.close_position(exit_price=0.985, reason="SL")

        assert result is not None
        assert result["net_pnl"] < 0

    def test_close_no_position(self, mock_settings, mock_db):
        """Clôturer sans position ouverte = None."""
        wallet = PaperWallet(mock_settings, mock_db)
        result = wallet.close_position(exit_price=1.0)
        assert result is None

    def test_panic_sell(self, mock_settings, mock_db):
        wallet = PaperWallet(mock_settings, mock_db)
        wallet.open_position("SUI/USDT", "LONG", 1.0, 10.0, 0.985, 1.03)

        result = wallet.panic_sell(current_price=0.95)
        assert result is not None
        assert result["reason"] == "PANIC"
        assert wallet.position is None

    def test_total_value_with_position(self, mock_settings, mock_db):
        wallet = PaperWallet(mock_settings, mock_db)
        wallet.open_position("SUI/USDT", "LONG", 1.0, 10.0, 0.985, 1.03)

        # La valeur totale doit inclure la position
        total = wallet.total_value(current_price=1.05)
        assert total > wallet.balance  # La position a de la valeur

    def test_reset_wallet(self, mock_settings, mock_db):
        wallet = PaperWallet(mock_settings, mock_db)
        wallet.open_position("SUI/USDT", "LONG", 1.0, 10.0, 0.985, 1.03)

        wallet.reset()

        assert wallet.balance == 100.0
        assert wallet.position is None
        assert wallet.total_trades == 0


class TestRiskManager:
    """Tests du gestionnaire de risque."""

    def test_can_trade_normal(self, mock_settings, mock_db):
        rm = RiskManager(mock_settings, mock_db)
        can, reason = rm.can_trade(balance=100.0, current_price=1.0)
        assert can is True
        assert reason == ""

    def test_cant_trade_insufficient_balance(self, mock_settings, mock_db):
        rm = RiskManager(mock_settings, mock_db)
        can, reason = rm.can_trade(balance=2.0, current_price=1.0)  # Moins de 5 USDT
        assert can is False
        assert "insuffisante" in reason.lower() or "Balance" in reason

    def test_cant_trade_daily_limit(self, mock_settings, mock_db):
        mock_db.get_daily_trade_count.return_value = 5  # Limite atteinte
        mock_settings.max_daily_trades = 5

        rm = RiskManager(mock_settings, mock_db)
        can, reason = rm.can_trade(balance=100.0, current_price=1.0)
        assert can is False

    def test_cant_trade_consecutive_losses(self, mock_settings, mock_db):
        mock_db.get_consecutive_losses.return_value = 3
        mock_settings.max_consecutive_losses = 3

        rm = RiskManager(mock_settings, mock_db)
        can, reason = rm.can_trade(balance=100.0, current_price=1.0)
        assert can is False

    def test_position_size_calculation(self, mock_settings, mock_db):
        rm = RiskManager(mock_settings, mock_db)
        qty = rm.calculate_position_size(balance=100.0, entry_price=1.0)
        # Risque 1% = 1 USDT, SL 1.5% = 0.015 USDT/unité
        # Quantité = 1 / 0.015 = 66.67
        assert abs(qty - 66.67) < 0.1

    def test_validate_sl_tp_valid(self, mock_settings, mock_db):
        rm = RiskManager(mock_settings, mock_db)
        valid, msg = rm.validate_sl_tp(1.0, 1.5, 3.0)
        assert valid is True

    def test_validate_sl_tp_no_sl(self, mock_settings, mock_db):
        rm = RiskManager(mock_settings, mock_db)
        valid, msg = rm.validate_sl_tp(1.0, 0, 3.0)
        assert valid is False

    def test_validate_sl_tp_tp_less_than_sl(self, mock_settings, mock_db):
        rm = RiskManager(mock_settings, mock_db)
        valid, msg = rm.validate_sl_tp(1.0, 2.0, 1.0)  # TP < SL
        assert valid is False

    def test_suspend_and_resume(self, mock_settings, mock_db):
        rm = RiskManager(mock_settings, mock_db)

        rm.suspend_trading("Test suspension")
        assert rm.is_suspended is True

        can, reason = rm.can_trade(100.0, 1.0)
        assert can is False

        rm.resume_trading()
        assert rm.is_suspended is False
