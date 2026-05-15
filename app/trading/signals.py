"""
Generateur de signaux de trading.
Implemente la strategie EMA 50 Pullback avec confirmation de bougie cloturee.
Score pondete par condition (>80 = STRONG, 60-80 = WEAK, <60 = NO TRADE).

AMELIORATIONS v2 :
- Scoring pondete remplace le systeme TRUE/FALSE
- Integration MarketRegimeFilter (filtre macro)
- Integration DecisionLogger (journal pedagogique)

 REGLE ABSOLUE : Aucun signal ne peut etre genere sur une bougie encore ouverte.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import pandas as pd
from loguru import logger

from app.core.constants import SIGNAL_LONG, SIGNAL_NONE
from app.core.config import Settings
from app.core.utils import is_candle_closed, now_utc
from app.trading.market_regime import MarketRegimeFilter, Regime
from app.trading.decision_logger import DecisionLogger


@dataclass
class Signal:
    """Représente un signal de trading généré par la stratégie."""

    type: str = SIGNAL_NONE             # LONG, SHORT, NONE, CLOSE
    symbol: str = "SUI/USDT"
    timeframe: str = "15m"
    entry_price: float = 0.0
    stop_loss_price: float = 0.0
    take_profit_price: float = 0.0
    candle_timestamp: int = 0            # Timestamp de la bougie clôturée
    confidence: float = 0.0             # Score de confiance 0-100
    reasons: list[str] = field(default_factory=list)
    generated_at: datetime = field(default_factory=now_utc)

    @property
    def is_actionable(self) -> bool:
        """True si le signal est exploitable (pas NONE)."""
        return self.type != SIGNAL_NONE

    @property
    def risk_reward(self) -> float:
        """Calcule le ratio risque/récompense du signal."""
        if self.entry_price <= 0 or self.stop_loss_price <= 0:
            return 0.0
        risk = abs(self.entry_price - self.stop_loss_price)
        reward = abs(self.take_profit_price - self.entry_price)
        return round(reward / risk, 2) if risk > 0 else 0.0

    def __str__(self) -> str:
        return (
            f"Signal({self.type} | {self.symbol} | "
            f"Entry: {self.entry_price:.4f} | "
            f"SL: {self.stop_loss_price:.4f} | "
            f"TP: {self.take_profit_price:.4f} | "
            f"Conf: {self.confidence:.0f}%)"
        )


# ─── Poids du scoring pondete ────────────────────────────────────
SCORE_WEIGHTS = {
    "regime":    30,   # Regime de marche favorable
    "ema_trend": 25,   # Prix au-dessus de l'EMA
    "pullback":  20,   # Pullback vers l'EMA
    "volume":    15,   # Volume superieur a la moyenne
    "candle":    10,   # Confirmation bougie haussiere
}
SCORE_MAX = sum(SCORE_WEIGHTS.values())   # 100
SCORE_STRONG_THRESHOLD = 80              # > 80 = STRONG SIGNAL
SCORE_WEAK_THRESHOLD = 60               # 60-80 = WEAK SIGNAL (possible)
SCORE_NOTRADE_THRESHOLD = 60            # < 60 = NO TRADE


class SignalGenerator:
    """
    Generateur de signaux de trading base sur la strategie EMA Pullback.

    v2 - Scoring pondete (remplace TRUE/FALSE) :
    - Regime filter (+30pts si TREND_UP)
    - EMA Trend       (+25pts si close > EMA)
    - Pullback        (+20pts si low proche EMA)
    - Volume          (+15pts si vol > 1.5x)
    - Candle strength (+10pts si bougie verte suffisante)

    Total > 80  -> STRONG SIGNAL (trade)
    Total 60-80 -> WEAK SIGNAL (trade si configure)
    Total < 60  -> NO TRADE

    Logique de protection :
    - Verifie TOUJOURS que la bougie est cloturee
    - Ne genere qu'un seul signal par bougie
    - Stocke le timestamp de la derniere bougie traitee

    Exemple:
        gen = SignalGenerator(settings, decision_logger)
        signal = gen.evaluate(df)
    """

    def __init__(
        self,
        settings: Settings,
        decision_logger: Optional[DecisionLogger] = None,
    ) -> None:
        self.settings = settings
        self.regime_filter = MarketRegimeFilter()
        self.decision_logger = decision_logger
        self._last_processed_candle_ts: int = 0
        self._signal_count_today: int = 0

    def evaluate(self, df: pd.DataFrame) -> Signal:
        """
        Evalue les conditions de la strategie sur les bougies cloturees.
        Utilise un scoring pondete pour qualifier la force du signal.

        Args:
            df: DataFrame avec indicateurs calcules (via Indicators.add_all)

        Returns:
            Signal de trading avec score et confiance
        """
        if df.empty or len(df) < self.settings.ema_period + 5:
            return Signal(type=SIGNAL_NONE, reasons=["Donnees insuffisantes"])

        closed_candle = df.iloc[-2]
        closed_candle_ts = int(df.index[-2].timestamp() * 1000)

        # Anti multi-signaux
        if closed_candle_ts == self._last_processed_candle_ts:
            return Signal(
                type=SIGNAL_NONE,
                candle_timestamp=closed_candle_ts,
                reasons=["Bougie deja analysee - attente prochaine cloture"],
            )

        if not is_candle_closed(closed_candle_ts, self.settings.timeframe):
            return Signal(
                type=SIGNAL_NONE,
                reasons=["Bougie pas encore cloturee - attente..."],
            )

        # ─── EXTRACTION DES DONNEES ─────────────────────────────────
        close = float(closed_candle["close"])
        open_ = float(closed_candle["open"])
        low = float(closed_candle["low"])
        high = float(closed_candle["high"])
        atr_pct = float(closed_candle.get("atr_pct", 0))
        volume_ratio = float(closed_candle.get("volume_ratio", 1))

        ema_col = f"ema_{self.settings.ema_period}"
        if ema_col not in df.columns:
            return Signal(type=SIGNAL_NONE, reasons=["EMA non calculee"])

        ema = float(closed_candle.get(ema_col, 0))
        ema_prev = float(df.iloc[-3].get(ema_col, 0)) if len(df) >= 3 else 0
        
        if pd.isna(ema) or ema == 0 or ema_prev == 0:
            return Signal(type=SIGNAL_NONE, reasons=["EMA invalide"])

        conditions = []
        reasons = []

        # ─── 1. FILTRE DE TENDANCE ──────────────────────────────────
        trend_ok = (close > ema) and (ema > ema_prev)
        if trend_ok:
            conditions.append({"name": "Trend", "result": True, "detail": f"Close {close:.4f} > EMA montante"})
        else:
            conditions.append({"name": "Trend", "result": False, "detail": "Prix sous EMA ou EMA baissiere"})
            reasons.append("Tendance invalide")

        # ─── 2. SETUP D'ENTREE (Pullback strict + Rejet + Volume) ──
        touched_ema = low <= (ema * 1.002)  # Approche 0.2% max
        body_pct = ((close - open_) / open_) * 100 if open_ > 0 else 0
        strong_rejection = (close > open_) and (body_pct > 0.25)  # Rejet net
        volume_ok = volume_ratio >= 1.2
        
        setup_ok = touched_ema and strong_rejection and volume_ok
        if setup_ok:
            conditions.append({"name": "Setup", "result": True, "detail": "Test EMA + Rejet net + Volume"})
        else:
            conditions.append({"name": "Setup", "result": False, "detail": "Pas de vrai rejet avec volume"})
            if not touched_ema:
                reasons.append("Pas de test de l'EMA")
            elif not strong_rejection:
                reasons.append("Rebond insuffisant (corps vert faible)")
            elif not volume_ok:
                reasons.append("Volume insuffisant sur le rebond")

        # ─── 3. FILTRE DE VOLATILITE (ATR) ─────────────────────────
        volatility_ok = atr_pct > 0.5  # ATR > 0.5%
        if volatility_ok:
            conditions.append({"name": "Volatility", "result": True, "detail": f"ATR {atr_pct:.2f}% > 0.5%"})
        else:
            conditions.append({"name": "Volatility", "result": False, "detail": f"ATR {atr_pct:.2f}% trop faible"})
            reasons.append("Manque de volatilite")

        self._last_processed_candle_ts = closed_candle_ts

        # ─── DECISION FINALE (Strict) ──────────────────────────────
        if trend_ok and setup_ok and volatility_ok:
            signal_type = SIGNAL_LONG
            decision = "SIGNAL"
            score = 100
            reasons.append("Toutes conditions rares validees (Trend + Pullback + ATR)")
            confidence = 100.0
        else:
            signal_type = SIGNAL_NONE
            decision = "REJECTED"
            score = 0
            confidence = 0.0
            failed = [c["name"] for c in conditions if not c["result"]]
            reason = f"Score insuffisant {score}/{SCORE_MAX} | FAIL: {', '.join(failed)}"

        # ─── LOG DECISION ────────────────────────────────────────────
        if self.decision_logger:
            self.decision_logger.log(
                symbol=self.settings.symbol,
                timeframe=self.settings.timeframe,
                candle_timestamp=closed_candle_ts,
                regime=regime_result.to_dict(),
                conditions=conditions,
                score=score,
                max_score=SCORE_MAX,
                signal_type=signal_type,
                decision=decision,
                reason=reason,
                extra={"close": close, "ema": ema, "atr": atr_val},
            )

        if signal_type == SIGNAL_NONE:
            return Signal(
                type=SIGNAL_NONE,
                candle_timestamp=closed_candle_ts,
                confidence=confidence,
                reasons=[reason] + [c["detail"] for c in conditions if not c["result"]],
            )

        # ─── Signal LONG valide ──────────────────────────────────────
        sl_price = close * (1 - self.settings.stop_loss_pct / 100)
        tp_price = close * (1 + self.settings.take_profit_pct / 100)

        signal = Signal(
            type=SIGNAL_LONG,
            symbol=self.settings.symbol,
            timeframe=self.settings.timeframe,
            entry_price=close,
            stop_loss_price=sl_price,
            take_profit_price=tp_price,
            candle_timestamp=closed_candle_ts,
            confidence=confidence,
            reasons=[reason] + [c["detail"] for c in conditions],
        )

        logger.info(
            "SIGNAL LONG | {} @ {:.4f} | SL: {:.4f} | TP: {:.4f} | Score: {}/{} ({:.0f}%)",
            signal.symbol, signal.entry_price, signal.stop_loss_price,
            signal.take_profit_price, score, SCORE_MAX, confidence
        )
        return signal

    def check_exit_conditions(
        self,
        position: dict,
        current_price: float,
        df: pd.DataFrame | None = None,
    ) -> str | None:
        """
        Vérifie si une position ouverte doit être clôturée.

        Conditions de sortie :
        - Stop Loss atteint
        - Take Profit atteint
        - Trailing Stop atteint (si activé)

        Args:
            position: Dict de la position ouverte (entry_price, stop_loss_price, etc.)
            current_price: Prix actuel du marché
            df: DataFrame optionnel pour conditions avancées

        Returns:
            Raison de sortie (TP, SL, TRAILING) ou None si on reste
        """
        entry_price = float(position.get("entry_price", 0))
        sl_price = float(position.get("stop_loss_price", 0))
        tp_price = float(position.get("take_profit_price", 0))

        if entry_price <= 0:
            return None

        # ─── Stop Loss ───────────────────────────────────────────────────
        if sl_price > 0 and current_price <= sl_price:
            loss_pct = ((current_price - entry_price) / entry_price) * 100
            logger.warning("🔴 STOP LOSS déclenché @ {:.4f} (perte: {:.2f}%)", current_price, loss_pct)
            return "SL"

        # ─── Take Profit ─────────────────────────────────────────────────
        if tp_price > 0 and current_price >= tp_price:
            profit_pct = ((current_price - entry_price) / entry_price) * 100
            logger.info("🟢 TAKE PROFIT déclenché @ {:.4f} (gain: {:.2f}%)", current_price, profit_pct)
            return "TP"

        # ─── Trailing Stop ───────────────────────────────────────────────
        if self.settings.trailing_stop:
            trailing_pct = self.settings.trailing_stop_pct / 100
            trailing_price = position.get("trailing_stop_price", 0)

            # Mettre à jour le trailing stop si le prix monte
            if current_price > entry_price:
                new_trailing = current_price * (1 - trailing_pct)
                if new_trailing > trailing_price:
                    position["trailing_stop_price"] = new_trailing

            # Vérifier déclenchement
            if trailing_price > 0 and current_price <= trailing_price:
                logger.info("🔵 TRAILING STOP déclenché @ {:.4f}", current_price)
                return "TRAILING"

        return None

    def reset_daily_count(self) -> None:
        """Remet à zéro le compteur de signaux quotidiens."""
        self._signal_count_today = 0

    def get_last_processed_candle(self) -> int:
        """Retourne le timestamp de la dernière bougie traitée."""
        return self._last_processed_candle_ts
