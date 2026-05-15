"""
Walk-Forward Backtesting Engine.

Evite l'overfitting en separant les donnees en fenetres :
- train window : optimisation parametres
- test window  : validation hors-echantillon

Methode rolling/sliding window.

Exemple de fenetres (train=30j, test=15j, step=15j) :
  Fenetre 1 : Train Jan1-Jan31, Test Feb1-Feb15
  Fenetre 2 : Train Jan16-Feb14, Test Feb15-Mar1
  ...

Output :
- equity curve par periode
- metriques agregees : winrate, profit factor, max drawdown, sharpe
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta

import numpy as np
import pandas as pd
from loguru import logger

from app.core.config import Settings
from app.core.constants import DEFAULT_MAKER_FEE, DEFAULT_SLIPPAGE_PCT, DEFAULT_TAKER_FEE
from app.core.utils import calculate_drawdown, calculate_pnl_pct, calculate_profit_factor, calculate_sharpe_ratio
from app.data.indicators import Indicators
from app.data.market_data import MarketData


@dataclass
class WindowResult:
    """Resultat d'une fenetre train/test."""
    window_id: int
    train_start: str
    train_end: str
    test_start: str
    test_end: str
    params: dict
    trades: int
    winrate: float
    profit_factor: float
    max_drawdown: float
    sharpe_ratio: float
    roi_pct: float
    equity_curve: list[float] = field(default_factory=list)


@dataclass
class WalkForwardResult:
    """Resultat complet du walk-forward."""
    symbol: str
    timeframe: str
    train_days: int
    test_days: int
    windows: list[WindowResult] = field(default_factory=list)

    @property
    def avg_winrate(self) -> float:
        if not self.windows:
            return 0.0
        return sum(w.winrate for w in self.windows) / len(self.windows)

    @property
    def avg_profit_factor(self) -> float:
        if not self.windows:
            return 0.0
        return sum(w.profit_factor for w in self.windows) / len(self.windows)

    @property
    def avg_max_drawdown(self) -> float:
        if not self.windows:
            return 0.0
        return sum(w.max_drawdown for w in self.windows) / len(self.windows)

    @property
    def avg_sharpe(self) -> float:
        if not self.windows:
            return 0.0
        return sum(w.sharpe_ratio for w in self.windows) / len(self.windows)

    @property
    def avg_roi(self) -> float:
        if not self.windows:
            return 0.0
        return sum(w.roi_pct for w in self.windows) / len(self.windows)

    @property
    def consistency_score(self) -> float:
        """Ratio de fenetres profitables (ROI > 0)."""
        if not self.windows:
            return 0.0
        profitable = sum(1 for w in self.windows if w.roi_pct > 0)
        return profitable / len(self.windows)

    def to_summary_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "total_windows": len(self.windows),
            "train_days": self.train_days,
            "test_days": self.test_days,
            "avg_winrate": round(self.avg_winrate, 2),
            "avg_profit_factor": round(self.avg_profit_factor, 3),
            "avg_max_drawdown": round(self.avg_max_drawdown, 2),
            "avg_sharpe": round(self.avg_sharpe, 3),
            "avg_roi_pct": round(self.avg_roi, 2),
            "consistency_score": round(self.consistency_score, 2),
        }


class WalkForwardEngine:
    """
    Moteur de walk-forward backtesting.

    Evite l'overfitting en testant la strategie sur des periodes
    hors-echantillon. Chaque fenetre de test est independante
    de la fenetre d'entrainement.

    Exemple:
        engine = WalkForwardEngine(settings, market_data)
        result = engine.run(train_days=30, test_days=15, step_days=15)
    """

    def __init__(self, settings: Settings, market_data: MarketData) -> None:
        self.settings = settings
        self.market_data = market_data
        self.indicators = Indicators()

    def run(
        self,
        train_days: int = 30,
        test_days: int = 15,
        step_days: int = 15,
        initial_balance: float = 100.0,
        total_days: int = 120,
    ) -> WalkForwardResult:
        """
        Lance le walk-forward sur la totalite des donnees disponibles.

        Args:
            train_days: Duree de la fenetre d'entrainement en jours
            test_days: Duree de la fenetre de test en jours
            step_days: Deplacement de la fenetre a chaque iteration
            initial_balance: Capital initial de chaque fenetre
            total_days: Historique total a utiliser

        Returns:
            WalkForwardResult avec les resultats de chaque fenetre
        """
        logger.info(
            "Walk-forward | Train: {}j | Test: {}j | Step: {}j | Total: {}j",
            train_days, test_days, step_days, total_days
        )

        # Recuperer toutes les donnees
        df_full = self.market_data.get_historical_ohlcv(
            symbol=self.settings.symbol,
            timeframe=self.settings.timeframe,
            days=total_days,
        )

        if df_full.empty:
            logger.error("Pas de donnees pour le walk-forward")
            return WalkForwardResult(
                symbol=self.settings.symbol,
                timeframe=self.settings.timeframe,
                train_days=train_days,
                test_days=test_days,
            )

        df_full = self.indicators.add_all(df_full, ema_period=self.settings.ema_period)
        result = WalkForwardResult(
            symbol=self.settings.symbol,
            timeframe=self.settings.timeframe,
            train_days=train_days,
            test_days=test_days,
        )

        total_rows = len(df_full)
        # Convertir jours en nombre de bougies
        candles_per_day = self._candles_per_day()
        train_candles = train_days * candles_per_day
        test_candles = test_days * candles_per_day
        step_candles = step_days * candles_per_day

        window_id = 0
        start_idx = 0

        while start_idx + train_candles + test_candles <= total_rows:
            train_df = df_full.iloc[start_idx : start_idx + train_candles]
            test_df = df_full.iloc[
                start_idx + train_candles : start_idx + train_candles + test_candles
            ]

            if len(test_df) < 10:
                break

            # Pour cette implementation, on utilise les parametres par defaut
            # (une version avancee ferait une optimisation sur train_df)
            params = {
                "ema": self.settings.ema_period,
                "tp_pct": self.settings.take_profit_pct,
                "sl_pct": self.settings.stop_loss_pct,
            }

            window_result = self._run_window(
                window_id=window_id,
                train_df=train_df,
                test_df=test_df,
                params=params,
                initial_balance=initial_balance,
            )
            result.windows.append(window_result)

            logger.info(
                "Fenetre {} | Test: {} -> {} | ROI: {:.1f}% | WR: {:.1f}%",
                window_id,
                window_result.test_start,
                window_result.test_end,
                window_result.roi_pct,
                window_result.winrate,
            )

            window_id += 1
            start_idx += step_candles

        logger.info(
            "Walk-forward termine | {} fenetres | ROI moy: {:.1f}% | "
            "WR moy: {:.1f}% | Consistance: {:.0f}%",
            len(result.windows),
            result.avg_roi,
            result.avg_winrate,
            result.consistency_score * 100,
        )

        return result

    def _run_window(
        self,
        window_id: int,
        train_df: pd.DataFrame,
        test_df: pd.DataFrame,
        params: dict,
        initial_balance: float,
    ) -> WindowResult:
        """Execute le backtest sur la fenetre de test."""
        ema = params["ema"]
        tp = params["tp_pct"]
        sl = params["sl_pct"]
        ema_col = f"ema_{ema}"
        vol_mult = self.settings.min_volume_multiplier

        balance = initial_balance
        equity_curve = [initial_balance]
        trades = []
        position = None

        for i in range(ema + 5, len(test_df)):
            candle = test_df.iloc[i]
            prev = test_df.iloc[i - 1]
            current_price = float(candle["close"])

            if position:
                # Surveiller SL/TP
                if float(candle["low"]) <= position["sl_price"]:
                    pnl = self._close_pos(position, position["sl_price"], balance)
                    balance += pnl
                    trades.append({"net_pnl": pnl, "pnl_pct": (pnl / position["value"]) * 100})
                    equity_curve.append(balance)
                    position = None
                    continue
                if float(candle["high"]) >= position["tp_price"]:
                    pnl = self._close_pos(position, position["tp_price"], balance)
                    balance += pnl
                    trades.append({"net_pnl": pnl, "pnl_pct": (pnl / position["value"]) * 100})
                    equity_curve.append(balance)
                    position = None
                    continue
                continue

            # Evaluer signal sur bougie precedente
            close = float(prev.get("close", 0))
            open_ = float(prev.get("open", 0))
            low = float(prev.get("low", 0))
            ema_val = float(prev.get(ema_col, 0))
            vol_ratio = float(prev.get("volume_ratio", 0))

            if ema_val == 0 or pd.isna(ema_val):
                continue

            if not (
                close > ema_val
                and low <= ema_val * 1.005
                and close > open_
                and (close - open_) / open_ > 0.001
                and vol_ratio >= vol_mult
            ):
                continue

            # Ouvrir position
            entry = float(candle["open"]) * (1 + DEFAULT_SLIPPAGE_PCT / 100)
            sl_price = entry * (1 - sl / 100)
            tp_price = entry * (1 + tp / 100)
            risk_amt = balance * (self.settings.max_risk_per_trade_pct / 100)
            sl_unit = entry * (sl / 100)
            qty = risk_amt / sl_unit if sl_unit > 0 else 0
            if qty <= 0:
                continue
            val = qty * entry
            if val > balance:
                qty = balance * 0.95 / entry
                val = qty * entry
            fee = val * DEFAULT_TAKER_FEE
            balance -= val + fee
            position = {"entry": entry, "qty": qty, "value": val, "sl_price": sl_price, "tp_price": tp_price, "fee": fee}

        # Fermer position ouverte en fin de fenetre
        if position:
            last_price = float(test_df.iloc[-1]["close"])
            pnl = self._close_pos(position, last_price, balance)
            balance += pnl
            trades.append({"net_pnl": pnl, "pnl_pct": (pnl / position["value"]) * 100})
            equity_curve.append(balance)

        # Calculer metriques
        winning = [t for t in trades if t["net_pnl"] > 0]
        losing = [t for t in trades if t["net_pnl"] <= 0]
        roi = ((balance - initial_balance) / initial_balance) * 100 if initial_balance > 0 else 0
        returns = [t["pnl_pct"] / 100 for t in trades]

        return WindowResult(
            window_id=window_id,
            train_start=str(train_df.index[0])[:10] if not train_df.empty else "N/A",
            train_end=str(train_df.index[-1])[:10] if not train_df.empty else "N/A",
            test_start=str(test_df.index[0])[:10] if not test_df.empty else "N/A",
            test_end=str(test_df.index[-1])[:10] if not test_df.empty else "N/A",
            params=params,
            trades=len(trades),
            winrate=(len(winning) / len(trades) * 100) if trades else 0.0,
            profit_factor=calculate_profit_factor(trades),
            max_drawdown=calculate_drawdown(equity_curve),
            sharpe_ratio=calculate_sharpe_ratio(returns),
            roi_pct=roi,
            equity_curve=equity_curve,
        )

    def _close_pos(self, position: dict, exit_price: float, balance: float) -> float:
        """Calcule le PnL net d'une cloture."""
        exit_val = position["qty"] * exit_price
        exit_fee = exit_val * DEFAULT_TAKER_FEE
        gross_pnl = (exit_price - position["entry"]) * position["qty"]
        return gross_pnl - exit_fee - position["fee"] + position["value"]

    def _candles_per_day(self) -> int:
        """Nombre de bougies par jour selon le timeframe."""
        mapping = {
            "1m": 1440, "3m": 480, "5m": 288,
            "15m": 96, "30m": 48, "1h": 24, "4h": 6, "1d": 1,
        }
        return mapping.get(self.settings.timeframe, 96)
