"""
Stratégie de trading et module de backtesting.
Backtest de la stratégie EMA 50 Pullback sur données historiques.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import numpy as np
import pandas as pd
from loguru import logger

from app.core.config import Settings
from app.core.constants import DEFAULT_MAKER_FEE, DEFAULT_SLIPPAGE_PCT, DEFAULT_TAKER_FEE
from app.core.utils import (
    calculate_drawdown,
    calculate_pnl_pct,
    calculate_profit_factor,
    calculate_sharpe_ratio,
    calculate_cagr,
    calculate_calmar_ratio,
    calculate_expectancy,
)
from app.data.indicators import Indicators
from app.data.market_data import MarketData
from app.trading.trailing_stop import TrailingStopManager


@dataclass
class BacktestResult:
    """Résultats complets d'un backtest."""

    symbol: str
    timeframe: str
    days: int
    start_date: str
    end_date: str
    initial_balance: float
    final_balance: float

    # ─── Métriques de performance ─────────────────────────────────
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    winrate: float = 0.0
    profit_factor: float = 0.0
    max_drawdown: float = 0.0
    sharpe_ratio: float = 0.0
    total_roi_pct: float = 0.0
    cagr: float = 0.0
    calmar_ratio: float = 0.0
    expectancy: float = 0.0
    avg_win: float = 0.0
    avg_loss: float = 0.0
    best_trade: float = 0.0
    worst_trade: float = 0.0
    avg_trade_duration_hours: float = 0.0
    total_fees: float = 0.0
    gross_profit: float = 0.0
    gross_loss: float = 0.0

    # ─── Données pour graphique ───────────────────────────────────
    trades: list[dict] = field(default_factory=list)
    equity_curve: list[float] = field(default_factory=list)
    equity_timestamps: list[str] = field(default_factory=list)

    # ─── Paramètres utilisés ──────────────────────────────────────
    params: dict = field(default_factory=dict)
    
    # ─── Stats par Régime ─────────────────────────────────────────
    regime_stats: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """Convertit en dict (sans les grandes listes)."""
        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "days": self.days,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "initial_balance": self.initial_balance,
            "final_balance": self.final_balance,
            "total_trades": self.total_trades,
            "winning_trades": self.winning_trades,
            "losing_trades": self.losing_trades,
            "winrate": self.winrate,
            "profit_factor": self.profit_factor,
            "max_drawdown": self.max_drawdown,
            "sharpe_ratio": self.sharpe_ratio,
            "total_roi_pct": self.total_roi_pct,
            "cagr": self.cagr,
            "calmar_ratio": self.calmar_ratio,
            "expectancy": self.expectancy,
            "avg_win": self.avg_win,
            "avg_loss": self.avg_loss,
            "best_trade": self.best_trade,
            "worst_trade": self.worst_trade,
            "total_fees": self.total_fees,
            "gross_profit": self.gross_profit,
            "gross_loss": self.gross_loss,
            "params": self.params,
        }


class Backtester:
    """
    Moteur de backtesting pour la stratégie EMA 50 Pullback.

    Simule fidèlement le comportement du bot sur des données historiques :
    - Respecte la règle de bougie clôturée
    - Applique les frais et le slippage
    - Gère les SL et TP
    - Calcule toutes les métriques de performance

    Exemple:
        bt = Backtester(settings, market_data)
        result = bt.run(days=30)
    """

    def __init__(self, settings: Settings, market_data: MarketData) -> None:
        self.settings = settings
        self.market_data = market_data
        self.indicators = Indicators()

    def run(
        self,
        days: int = 30,
        initial_balance: float = 100.0,
        # Tendance
        ema_fast: int = 50,
        ema_slow: int = 200,
        # Volatilité
        min_atr_pct: float = 0.4,
        max_atr_pct: float = 3.0,
        # Risk / Reward
        risk_per_trade_pct: float = 1.0,
        use_atr_sl: bool = True,
        sl_atr_multiplier: float = 1.5,
        sl_pct: float = 2.0,
        use_rr: bool = True,
        rr_ratio: float = 2.0,
        tp_pct: float = 4.0,
        # Frais
        fee_pct: float = 0.1,
        slippage_pct: float = 0.05,
        # Session / Marché
        trade_high_volume_only: bool = False,
        # --- NOUVEAUX PARAMÈTRES RÉGIME ---
        # TREND
        trend_adx_min: float = 22.0,
        trend_ema_slope_min: float = 0.02,
        trend_pullback_buffer: float = 1.003,
        trend_min_score: int = 12,
        trend_sl_factor: float = 1.0,
        trend_rr_factor: float = 1.0,
        max_trend_losses: int = 4,
        trend_cooldown: int = 10,
        # RANGE
        range_adx_max: float = 14.0,
        range_rsi_buy: float = 32.0,
        range_rsi_sell: float = 68.0,
        range_rejection_min: float = 0.35,
        range_min_score: int = 8,
        range_sl_factor: float = 0.75,
        range_rr_factor: float = 0.75,
        max_range_losses: int = 2,
        range_cooldown: int = 5,
        # NO_TRADE / CHAOS
        no_trade_adx_low: float = 15.0,
        no_trade_adx_high: float = 20.0,
        chaos_atr_max: float = 2.8,
        agressivity: float = 20.0,
    ) -> BacktestResult:
        """
        Lance le backtest sur l'historique.

        Args:
            days: Nombre de jours d'historique à tester
            initial_balance: Capital de départ en USDT
            ema_period: Période EMA (surcharge le setting)
            tp_pct: Take Profit en % (surcharge)
            sl_pct: Stop Loss en % (surcharge)

        Returns:
            BacktestResult avec toutes les métriques
        """
        logger.info("🔬 Démarrage backtest avancé | {} jours | EMA {}/{} | RR: {}",
                   days, ema_fast, ema_slow, rr_ratio)

        # ─── 1. Récupérer les données historiques ─────────────────
        df = self.market_data.get_historical_ohlcv(
            symbol=self.settings.symbol,
            timeframe=self.settings.timeframe,
            days=days,
        )

        if df.empty or len(df) < ema_slow + 50:
            logger.error("❌ Données insuffisantes pour le backtest")
            return BacktestResult(
                symbol=self.settings.symbol,
                timeframe=self.settings.timeframe,
                days=days,
                start_date="N/A",
                end_date="N/A",
                initial_balance=initial_balance,
                final_balance=initial_balance,
            )

        # ─── 2. Calculer les indicateurs manquants ────────────────────
        df = self.indicators.add_all(df, ema_period=ema_fast)
        if f"ema_{ema_slow}" not in df.columns:
            df = self.indicators.add_ema(df, period=ema_slow)

        # ─── 3. Simulation trade par trade ───────────────────────
        balance = initial_balance
        equity_curve = [initial_balance]
        equity_timestamps = [df.index[0].isoformat()]
        trades = []
        position = None
        total_fees = 0.0

        ts_mgr = TrailingStopManager(atr_multiplier=sl_atr_multiplier, use_breakeven=True)
        ema_f_col = f"ema_{ema_fast}"
        ema_s_col = f"ema_{ema_slow}"
        
        consecutive_losses = 0
        cooldown_remaining = 0

        # On itère à partir de la bougie slow_ema + 1
        for i in range(ema_slow + 5, len(df)):
            candle = df.iloc[i]
            prev_candle = df.iloc[i - 1]

            if cooldown_remaining > 0:
                cooldown_remaining -= 1

            current_price = float(candle["close"])

            # ─── Évaluation signal sur bougie PRÉCÉDENTE (clôturée) ─
            closed = prev_candle
            close = float(closed["close"])
            open_ = float(closed["open"])
            low = float(closed["low"])
            atr_pct = float(closed.get("atr_pct", 0))
            atr_val = float(closed.get("atr", 0))
            ema_f_val = float(closed.get(ema_f_col, 0))
            ema_s_val = float(closed.get(ema_s_col, 0))
            volume_ratio = float(closed.get("volume_ratio", 1))
            adx_val = float(closed.get("adx", 0))
            rsi_val = float(closed.get("rsi", 50))
            
            ema_prev = float(df.iloc[i-2].get(ema_f_col, 0)) if i >= 2 else 0

            if pd.isna(ema_f_val) or ema_f_val == 0 or ema_prev == 0 or ema_s_val == 0:
                continue

            # ─── Filtre de Sessions (Marché) ───────────────────────
            if trade_high_volume_only:
                hour = closed.name.hour
                # On évite les heures creuses (par ex: 22h à 06h UTC)
                if hour < 6 or hour >= 22:
                    continue

            # ─── Surveillance position ouverte ─────────────────────
            if position:
                # Mise a jour du trailing stop avec le close precedent
                new_sl, _ = ts_mgr.update(position["ts_state"], current_price=close, atr=atr_val)
                position["sl_price"] = new_sl
                sl_price = position["sl_price"]
                tp_price = position["tp_price"]

                # Vérifier SL (utiliser le LOW de la bougie actuelle)
                if float(candle["low"]) <= sl_price:
                    exit_price = min(sl_price, float(candle["open"])) * (1 - slippage_pct / 100)
                    trade = self._close_position(position, exit_price, "SL_OR_TRAILING", candle)
                    trades.append(trade)
                    balance += trade["net_pnl"] + position["value"]
                    total_fees += trade["fees"]
                    equity_curve.append(balance)
                    equity_timestamps.append(str(df.index[i]))
                    reg = position.get("market_regime")
                    position = None
                    if trade["net_pnl"] < 0:
                        consecutive_losses += 1
                        # Cooldown adapté au régime
                        cooldown_remaining = trend_cooldown if reg == "TREND" else range_cooldown
                    else:
                        consecutive_losses = 0
                    continue

                # Vérifier TP (utiliser le HIGH de la bougie actuelle)
                if float(candle["high"]) >= tp_price:
                    exit_price = tp_price * (1 + slippage_pct / 100)
                    exit_price = min(exit_price, tp_price)  # Ne pas dépasser le TP
                    trade = self._close_position(position, tp_price, "TP", candle)
                    trades.append(trade)
                    balance += trade["net_pnl"] + position["value"]
                    total_fees += trade["fees"]
                    equity_curve.append(balance)
                    equity_timestamps.append(str(df.index[i]))
                    position = None
                    consecutive_losses = 0
                    continue

                # Sortie de Mean Reversion (Signal de Vente en Range)
                if position.get("market_regime") == "RANGE" and rsi_val > range_rsi_sell:
                    exit_price = current_price * (1 - slippage_pct / 100)
                    trade = self._close_position(position, exit_price, "RSI_EXIT", candle)
                    trades.append(trade)
                    balance += trade["net_pnl"] + position["value"]
                    total_fees += trade["fees"]
                    equity_curve.append(balance)
                    equity_timestamps.append(str(df.index[i]))
                    position = None
                    # Cooldown spécifique au régime
                    cooldown_remaining = range_cooldown
                    continue

                continue  # Position ouverte, pas de nouvelle entrée

            if cooldown_remaining > 0:
                continue

            # ─── Détection de Régime de Marché ─────────────────────────
            ema_slope = ema_f_val - ema_prev
            
            # Classification simplifiée et continue
            if adx_val >= trend_adx_min and abs(ema_slope) >= trend_ema_slope_min:
                regime = "TREND"
            elif adx_val <= range_adx_max:
                regime = "RANGE"
            elif (no_trade_adx_low <= adx_val <= no_trade_adx_high):
                regime = "NO_TRADE"
            else:
                # Par défaut, si on est entre les deux (ex: ADX 18), on reste prudent
                regime = "NO_TRADE"
                
            # Filtre volatilité extrême (Chaos)
            if atr_pct > chaos_atr_max:
                regime = "NO_TRADE"

            if regime == "NO_TRADE":
                continue

            # ─── Calcul de l'impact de l'Agressivité ──────────────────
            # Impact sur les scores (agressivity 0-100)
            # Agressivity 20 = Base. Agressivity 100 = Réduction du score req de 8-10 pts.
            score_mod = (agressivity - 20) / 8
            
            # Impact sur les buffers (plus c'est haut, plus on accepte des pullbacks lointains)
            # Agressivity 100 ajoute +0.05 au multiplicateur
            eff_trend_buffer = trend_pullback_buffer + (agressivity / 2000)
            
            # RSI Buffer (plus c'est haut, plus on accepte des entrées RSI moins "extrêmes")
            eff_rsi_buffer = 5 + (agressivity / 10)

            # ─── Scoring System (Qualité) selon le Régime ──────────
            score = 0
            body_pct = ((close - open_) / open_) * 100 if open_ > 0 else 0
            strong_rejection = (close > open_) and (body_pct > 0.15)
            
            volume_ok = volume_ratio >= 1.2
            if volume_ok: score += 15
            
            active_rr = rr_ratio
            active_sl_mult = sl_atr_multiplier
            active_sl_pct = sl_pct

            if regime == "TREND":
                # 🔥 Mode TREND : Tendance claire
                trend_losses = len([t for t in trades[-max_trend_losses:] if t["market_regime"] == "TREND" and t["net_pnl"] < 0])
                if trend_losses >= max_trend_losses:
                    continue

                trend_ok = (close > ema_f_val) and (ema_f_val > ema_s_val)
                if trend_ok: score += 30
                
                touched_ema = low <= (ema_f_val * eff_trend_buffer)
                if touched_ema: score += 20
                
                if strong_rejection: score += 20
                
                volatility_ok = (atr_pct >= min_atr_pct)
                if volatility_ok: score += 15

                # Le score est maintenant le filtre principal, modulé par l'agressivité
                if score < (trend_min_score - score_mod):
                    continue

                # Condition minimale : être dans le sens de la tendance
                if not trend_ok:
                    continue

                active_rr = rr_ratio * trend_rr_factor
                active_sl_mult = sl_atr_multiplier * trend_sl_factor
                active_sl_pct = sl_pct * trend_sl_factor

            elif regime == "RANGE":
                # ⚪ Mode RANGE : Mean Reversion
                range_losses = len([t for t in trades[-max_range_losses:] if t["market_regime"] == "RANGE" and t["net_pnl"] < 0])
                if range_losses >= max_range_losses:
                    continue

                # On achète si RSI bas (ou proche du seuil, modulé par agressivité)
                rsi_ok = rsi_val < (range_rsi_buy + eff_rsi_buffer) 
                if rsi_val < range_rsi_buy: score += 40
                
                if body_pct > range_rejection_min: score += 30
                
                if strong_rejection: score += 20

                if score < (range_min_score - score_mod):
                    continue

                if not rsi_ok:
                    continue

                # En range, on vise moins loin et on coupe plus vite
                active_rr = rr_ratio * range_rr_factor
                active_sl_mult = sl_atr_multiplier * range_sl_factor
                active_sl_pct = sl_pct * range_sl_factor

            # ─── Ouverture de la position ─────────────────────────
            entry_price = float(candle["open"])
            entry_price_with_slip = entry_price * (1 + slippage_pct / 100)

            # Calcul du SL dynamique (ATR ou % fixe)
            if use_atr_sl and atr_val > 0:
                sl_dist = atr_val * active_sl_mult
                sl_price = entry_price_with_slip - sl_dist
            else:
                sl_price = entry_price_with_slip * (1 - active_sl_pct / 100)
                
            # Calcul du TP dynamique (SL * RR ratio) ou fixe
            if use_rr:
                risk_amount_price = entry_price_with_slip - sl_price
                tp_price = entry_price_with_slip + (risk_amount_price * active_rr)
            else:
                tp_price = entry_price_with_slip * (1 + tp_pct / 100)

            # Calcul de la taille de position
            risk_amount = balance * (risk_per_trade_pct / 100)
            sl_per_unit = entry_price_with_slip - sl_price
            quantity = risk_amount / sl_per_unit if sl_per_unit > 0 else 0

            if quantity <= 0:
                continue

            position_value = quantity * entry_price_with_slip
            if position_value > balance:
                quantity = balance * 0.95 / entry_price_with_slip
                position_value = quantity * entry_price_with_slip

            entry_fee = position_value * (fee_pct / 100)
            balance -= (position_value + entry_fee)
            total_fees += entry_fee
            
            ts_state = ts_mgr.init_state(entry_price=entry_price_with_slip, initial_sl=sl_price)

            position = {
                "entry_price": entry_price_with_slip,
                "quantity": quantity,
                "value": position_value,
                "sl_price": sl_price,
                "tp_price": tp_price,
                "entry_time": str(df.index[i]),
                "entry_fee": entry_fee,
                "ts_state": ts_state,
                "market_regime": regime,
                "adx": adx_val,
                "rsi": rsi_val,
                "atr": atr_val,
                "ema_slope": ema_slope,
                "setup_score": score,
            }

        # ─── Clôturer la position finale si ouverte ──────────────
        if position:
            last_price = float(df.iloc[-1]["close"])
            trade = self._close_position(position, last_price, "END", df.iloc[-1])
            trades.append(trade)
            balance += trade["net_pnl"] + position["value"]
            total_fees += trade["fees"]
            equity_curve.append(balance)

        # ─── 4. Calcul des métriques ─────────────────────────────
        result = self._calculate_metrics(
            trades=trades,
            equity_curve=equity_curve,
            equity_timestamps=equity_timestamps,
            initial_balance=initial_balance,
            final_balance=balance,
            df=df,
            days=days,
            total_fees=total_fees,
            params={
                "ema_fast": ema_fast,
                "ema_slow": ema_slow,
                "min_atr": min_atr_pct,
                "max_atr": max_atr_pct,
                "risk_pct": risk_per_trade_pct,
                "use_atr_sl": use_atr_sl,
                "sl_atr_mult": sl_atr_multiplier if use_atr_sl else "N/A",
                "sl_pct": sl_pct if not use_atr_sl else "N/A",
                "use_rr": use_rr,
                "rr_ratio": rr_ratio if use_rr else "N/A",
                "tp_pct": tp_pct if not use_rr else "N/A",
                "high_vol_only": trade_high_volume_only,
                "fee_pct": fee_pct,
                "slippage_pct": slippage_pct,
                # Régime Params
                "trend_adx_min": trend_adx_min,
                "trend_ema_slope_min": trend_ema_slope_min,
                "trend_pullback_buffer": trend_pullback_buffer,
                "trend_min_score": trend_min_score,
                "range_adx_max": range_adx_max,
                "range_rsi_buy": range_rsi_buy,
                "range_rsi_sell": range_rsi_sell,
                "range_rejection_min": range_rejection_min,
                "range_min_score": range_min_score,
                "no_trade_adx_low": no_trade_adx_low,
                "no_trade_adx_high": no_trade_adx_high,
                "chaos_atr_max": chaos_atr_max,
                "agressivity": agressivity,
                "range_sl_factor": range_sl_factor,
                "range_rr_factor": range_rr_factor,
                "trend_sl_factor": trend_sl_factor,
                "trend_rr_factor": trend_rr_factor,
                "max_trend_losses": max_trend_losses,
                "max_range_losses": max_range_losses,
                "trend_cooldown": trend_cooldown,
                "range_cooldown": range_cooldown,
            },
        )

        logger.info(
            "✅ Backtest terminé | Trades: {} | Winrate: {:.1f}% | ROI: {:.2f}% | "
            "Drawdown: {:.1f}% | Sharpe: {:.2f}",
            result.total_trades, result.winrate, result.total_roi_pct,
            result.max_drawdown, result.sharpe_ratio
        )

        return result

    def _close_position(
        self, position: dict, exit_price: float, reason: str, candle
    ) -> dict:
        """Calcule le résultat d'une clôture de position."""
        entry_price = position["entry_price"]
        quantity = position["quantity"]
        position_value = position["value"]

        exit_value = quantity * exit_price
        exit_fee = exit_value * DEFAULT_TAKER_FEE
        gross_pnl = (exit_price - entry_price) * quantity
        net_pnl = gross_pnl - exit_fee - position["entry_fee"]

        return {
            "entry_price": entry_price,
            "exit_price": exit_price,
            "quantity": quantity,
            "position_value": position_value,
            "gross_pnl": gross_pnl,
            "net_pnl": net_pnl,
            "pnl_pct": calculate_pnl_pct(entry_price, exit_price),
            "fees": exit_fee + position["entry_fee"],
            "reason": reason,
            "entry_time": position["entry_time"],
            "exit_time": str(candle.name) if hasattr(candle, "name") else "",
            "market_regime": position.get("market_regime", "UNKNOWN"),
            "adx": position.get("adx", 0.0),
            "rsi": position.get("rsi", 0.0),
            "atr": position.get("atr", 0.0),
            "ema_slope": position.get("ema_slope", 0.0),
            "setup_score": position.get("setup_score", 0),
        }

    def _calculate_metrics(
        self,
        trades: list[dict],
        equity_curve: list[float],
        equity_timestamps: list[str],
        initial_balance: float,
        final_balance: float,
        df: pd.DataFrame,
        days: int,
        total_fees: float,
        params: dict,
    ) -> BacktestResult:
        """Calcule toutes les métriques de performance."""
        winning = [t for t in trades if t["net_pnl"] > 0]
        losing = [t for t in trades if t["net_pnl"] <= 0]

        returns = [t["pnl_pct"] / 100 for t in trades]
        roi = ((final_balance - initial_balance) / initial_balance) * 100 if initial_balance > 0 else 0
        cagr = calculate_cagr(initial_balance, final_balance, days)
        max_drawdown = calculate_drawdown(equity_curve)
        
        gross_profit = sum(t["net_pnl"] for t in winning) if winning else 0.0
        gross_loss = abs(sum(t["net_pnl"] for t in losing)) if losing else 0.0
        
        winrate = (len(winning) / len(trades) * 100) if trades else 0.0
        avg_win = (gross_profit / len(winning)) if winning else 0.0
        avg_loss = (-gross_loss / len(losing)) if losing else 0.0
        expectancy = calculate_expectancy(winrate, avg_win, avg_loss)

        # Calcul par régime
        regime_stats = {}
        for reg in ["TREND", "RANGE"]:
            reg_trades = [t for t in trades if t.get("market_regime") == reg]
            if reg_trades:
                r_win = [t for t in reg_trades if t["net_pnl"] > 0]
                r_lose = [t for t in reg_trades if t["net_pnl"] <= 0]
                r_winrate = (len(r_win) / len(reg_trades)) * 100
                r_g_profit = sum(t["net_pnl"] for t in r_win) if r_win else 0.0
                r_g_loss = abs(sum(t["net_pnl"] for t in r_lose)) if r_lose else 0.0
                r_avg_win = r_g_profit / len(r_win) if r_win else 0.0
                r_avg_loss = r_g_loss / len(r_lose) if r_lose else 0.0
                r_pf = (r_g_profit / r_g_loss) if r_g_loss > 0 else (999.0 if r_g_profit > 0 else 0.0)
                r_exp = calculate_expectancy(r_winrate, r_avg_win, r_avg_loss)
                
                # Durée moyenne
                durations = []
                for t in reg_trades:
                    if t.get("entry_time") and t.get("exit_time"):
                        try:
                            d1 = pd.to_datetime(t["entry_time"])
                            d2 = pd.to_datetime(t["exit_time"])
                            durations.append((d2 - d1).total_seconds() / 3600)
                        except: pass
                avg_dur = sum(durations) / len(durations) if durations else 0.0

                regime_stats[reg] = {
                    "total": len(reg_trades),
                    "winrate": r_winrate,
                    "profit_factor": r_pf,
                    "expectancy": r_exp,
                    "avg_duration": avg_dur
                }

        return BacktestResult(
            symbol=self.settings.symbol,
            timeframe=self.settings.timeframe,
            days=days,
            start_date=str(df.index[0])[:10] if not df.empty else "N/A",
            end_date=str(df.index[-1])[:10] if not df.empty else "N/A",
            initial_balance=initial_balance,
            final_balance=final_balance,
            total_trades=len(trades),
            winning_trades=len(winning),
            losing_trades=len(losing),
            winrate=winrate,
            profit_factor=calculate_profit_factor(trades),
            max_drawdown=max_drawdown,
            sharpe_ratio=calculate_sharpe_ratio(returns),
            total_roi_pct=roi,
            cagr=cagr,
            calmar_ratio=calculate_calmar_ratio(cagr, max_drawdown),
            expectancy=expectancy,
            avg_win=avg_win,
            avg_loss=avg_loss,
            best_trade=max((t["net_pnl"] for t in trades), default=0),
            worst_trade=min((t["net_pnl"] for t in trades), default=0),
            total_fees=total_fees,
            gross_profit=gross_profit,
            gross_loss=gross_loss,
            trades=trades,
            equity_curve=equity_curve,
            equity_timestamps=equity_timestamps,
            params=params,
            regime_stats=regime_stats,
        )
