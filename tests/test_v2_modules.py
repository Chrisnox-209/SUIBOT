"""
Tests unitaires pour les nouveaux modules v2 :
- MarketRegimeFilter
- TrailingStopManager
- DecisionLogger
- WalkForwardEngine (structure)
- Signal scoring pondéré
"""

from __future__ import annotations

import pytest
import pandas as pd
import numpy as np
from datetime import datetime
from pathlib import Path


# ─── Helpers de fixtures ────────────────────────────────────────────

def make_ohlcv_df(n: int = 200, trend: str = "up") -> pd.DataFrame:
    """Génère un DataFrame OHLCV synthétique pour les tests."""
    dates = pd.date_range("2026-01-01", periods=n, freq="15min")
    base = 1.5
    prices = []
    for i in range(n):
        if trend == "up":
            price = base + i * 0.005 + np.random.normal(0, 0.01)
        elif trend == "down":
            price = base + (n - i) * 0.005 + np.random.normal(0, 0.01)
        else:  # range
            price = base + np.sin(i / 10) * 0.05 + np.random.normal(0, 0.005)
        prices.append(max(price, 0.1))

    df = pd.DataFrame({
        "open": prices,
        "high": [p * 1.003 for p in prices],
        "low": [p * 0.997 for p in prices],
        "close": prices,
        "volume": [1_000_000 + np.random.randint(-200_000, 200_000) for _ in range(n)],
    }, index=dates)
    return df


# ─── Tests MarketRegimeFilter ───────────────────────────────────────

class TestMarketRegimeFilter:
    """Tests du filtre de régime de marché."""

    def test_import(self):
        """Vérifie que le module s'importe correctement."""
        from app.trading.market_regime import MarketRegimeFilter, Regime
        f = MarketRegimeFilter()
        assert f is not None

    def test_returns_unknown_on_empty_df(self):
        """Retourne UNKNOWN si pas assez de données."""
        from app.trading.market_regime import MarketRegimeFilter, Regime
        from app.data.indicators import Indicators
        f = MarketRegimeFilter()
        df = pd.DataFrame()
        result = f.analyze(df)
        assert result.regime == Regime.UNKNOWN
        assert result.allows_long is False

    def test_analyze_trending_data(self):
        """Détecte une tendance haussière sur données synthétiques."""
        from app.trading.market_regime import MarketRegimeFilter
        from app.data.indicators import Indicators
        df = make_ohlcv_df(n=200, trend="up")
        df = Indicators.add_all(df, ema_period=50)
        f = MarketRegimeFilter()
        result = f.analyze(df, ema_period=50)
        # On ne teste pas le régime exact (dépend des données)
        # mais on vérifie que le résultat est structuré
        assert result.regime is not None
        assert 0.0 <= result.confidence <= 1.0
        assert isinstance(result.allows_long, bool)

    def test_to_dict_keys(self):
        """Vérifie les clés du dict de résultat."""
        from app.trading.market_regime import MarketRegimeFilter
        from app.data.indicators import Indicators
        df = make_ohlcv_df(n=100)
        df = Indicators.add_all(df, ema_period=50)
        f = MarketRegimeFilter()
        result = f.analyze(df)
        d = result.to_dict()
        assert "regime" in d
        assert "confidence" in d
        assert "adx" in d
        assert "ema_slope_pct" in d
        assert "allows_long" in d


# ─── Tests TrailingStopManager ──────────────────────────────────────

class TestTrailingStopManager:
    """Tests du gestionnaire de trailing stop."""

    def test_import(self):
        from app.trading.trailing_stop import TrailingStopManager
        ts = TrailingStopManager()
        assert ts is not None

    def test_init_state(self):
        from app.trading.trailing_stop import TrailingStopManager
        ts = TrailingStopManager()
        state = ts.init_state(entry_price=1.50, initial_sl=1.475)
        assert state.current_sl == 1.475
        assert state.entry_price == 1.50
        assert state.is_at_breakeven is False
        assert state.risk_distance == pytest.approx(0.025, abs=1e-6)

    def test_breakeven_triggered(self):
        """Le break-even s'active quand le prix dépasse entry + 1R."""
        from app.trading.trailing_stop import TrailingStopManager
        ts = TrailingStopManager(atr_multiplier=1.5, use_breakeven=True)
        state = ts.init_state(entry_price=1.50, initial_sl=1.475)
        # 1R = 0.025, donc break-even à 1.525
        new_sl, event = ts.update(state, current_price=1.53, atr=0.01)
        assert state.is_at_breakeven is True
        assert new_sl >= state.entry_price

    def test_sl_never_goes_down(self):
        """Le SL ne peut jamais descendre."""
        from app.trading.trailing_stop import TrailingStopManager
        ts = TrailingStopManager()
        state = ts.init_state(entry_price=1.50, initial_sl=1.475)
        # Premier update : prix monte
        sl1, _ = ts.update(state, current_price=1.55, atr=0.02)
        # Deuxième update : prix redescend
        sl2, _ = ts.update(state, current_price=1.51, atr=0.02)
        assert sl2 >= sl1  # Le SL ne baisse jamais

    def test_stopped_out(self):
        """Détecte correctement un stop-out."""
        from app.trading.trailing_stop import TrailingStopManager
        ts = TrailingStopManager()
        state = ts.init_state(entry_price=1.50, initial_sl=1.475)
        assert ts.is_stopped_out(state, current_price=1.46) is True
        assert ts.is_stopped_out(state, current_price=1.50) is False

    def test_get_summary(self):
        """Vérifie les clés du résumé."""
        from app.trading.trailing_stop import TrailingStopManager
        ts = TrailingStopManager()
        state = ts.init_state(entry_price=1.50, initial_sl=1.475)
        summary = ts.get_summary(state, current_price=1.52)
        assert "current_sl" in summary
        assert "unrealized_r" in summary
        assert "is_at_breakeven" in summary


# ─── Tests DecisionLogger ───────────────────────────────────────────

class TestDecisionLogger:
    """Tests du journal de décisions."""

    def test_import(self):
        from app.trading.decision_logger import DecisionLogger
        dl = DecisionLogger(log_path="logs/test_decisions.jsonl")
        assert dl is not None

    def test_log_creates_entry(self, tmp_path):
        from app.trading.decision_logger import DecisionLogger
        log_file = tmp_path / "test.jsonl"
        dl = DecisionLogger(log_path=str(log_file))
        entry = dl.log(
            symbol="SUI/USDT",
            timeframe="15m",
            candle_timestamp=1000000,
            regime={"regime": "TREND_UP", "confidence": 0.8, "allows_long": True},
            conditions=[
                {"name": "EMA Trend", "result": True, "detail": "close > ema"},
                {"name": "Volume", "result": False, "detail": "vol trop faible"},
            ],
            score=75,
            max_score=100,
            signal_type="NONE",
            decision="REJECTED",
            reason="Volume insuffisant",
        )
        assert entry["decision"] == "REJECTED"
        assert entry["score"] == 75
        assert log_file.exists()

    def test_get_recent(self, tmp_path):
        from app.trading.decision_logger import DecisionLogger
        dl = DecisionLogger(log_path=str(tmp_path / "test.jsonl"))
        for i in range(5):
            dl.log(
                symbol="SUI/USDT", timeframe="15m", candle_timestamp=i,
                regime={"regime": "RANGE"}, conditions=[],
                score=30, max_score=100, signal_type="NONE",
                decision="REJECTED", reason=f"test {i}",
            )
        recent = dl.get_recent(limit=3)
        assert len(recent) == 3

    def test_clear(self, tmp_path):
        from app.trading.decision_logger import DecisionLogger
        log_file = tmp_path / "test.jsonl"
        dl = DecisionLogger(log_path=str(log_file))
        dl.log(
            symbol="SUI/USDT", timeframe="15m", candle_timestamp=1,
            regime={}, conditions=[], score=0, max_score=100,
            signal_type="NONE", decision="REJECTED", reason="test",
        )
        dl.clear()
        assert len(dl._buffer) == 0


# ─── Tests scoring pondéré dans signals.py ──────────────────────────

class TestSignalScoring:
    """Vérifie le système de scoring pondéré."""

    def test_score_weights_sum_to_100(self):
        from app.trading.signals import SCORE_WEIGHTS, SCORE_MAX
        assert sum(SCORE_WEIGHTS.values()) == 100
        assert SCORE_MAX == 100

    def test_thresholds(self):
        from app.trading.signals import SCORE_STRONG_THRESHOLD, SCORE_WEAK_THRESHOLD
        assert SCORE_STRONG_THRESHOLD > SCORE_WEAK_THRESHOLD
        assert SCORE_STRONG_THRESHOLD <= 100
        assert SCORE_WEAK_THRESHOLD >= 0


# ─── Tests WalkForward (structure) ──────────────────────────────────

class TestWalkForwardResult:
    """Tests sur la structure des résultats walk-forward."""

    def test_empty_result_metrics(self):
        from app.trading.walk_forward import WalkForwardResult
        result = WalkForwardResult(symbol="SUI/USDT", timeframe="15m", train_days=30, test_days=15)
        assert result.avg_winrate == 0.0
        assert result.consistency_score == 0.0

    def test_to_summary_dict(self):
        from app.trading.walk_forward import WalkForwardResult, WindowResult
        result = WalkForwardResult(symbol="SUI/USDT", timeframe="15m", train_days=30, test_days=15)
        result.windows.append(WindowResult(
            window_id=0, train_start="2026-01-01", train_end="2026-01-31",
            test_start="2026-02-01", test_end="2026-02-15",
            params={}, trades=10, winrate=60.0, profit_factor=1.5,
            max_drawdown=5.0, sharpe_ratio=1.2, roi_pct=3.5,
        ))
        summary = result.to_summary_dict()
        assert summary["total_windows"] == 1
        assert summary["avg_winrate"] == 60.0
        assert summary["consistency_score"] == 1.0  # 100% de fenetres profitables
