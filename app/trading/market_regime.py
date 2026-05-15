"""
Détection du régime de marché.

Analyse la structure du marché pour classifier son état en :
- TREND_UP   : Tendance haussière claire → autorise les LONG
- TREND_DOWN : Tendance baissière claire → bloque (pas de short implémenté)
- RANGE      : Marché sans direction → bloque ou réduit la confiance

Méthodes :
- Pente de l'EMA50 (angle de la tendance)
- ADX (force de la tendance via pandas_ta)
- ATR% (volatilité normalisée)
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import numpy as np
import pandas as pd
import pandas_ta as ta
from loguru import logger


class Regime(str, Enum):
    """Régimes de marché possibles."""
    TREND_UP = "TREND_UP"
    TREND_DOWN = "TREND_DOWN"
    RANGE = "RANGE"
    UNKNOWN = "UNKNOWN"


@dataclass
class RegimeResult:
    """Résultat de l'analyse de régime."""
    regime: Regime
    confidence: float           # 0.0 à 1.0
    adx: float                  # Force de la tendance (0-100)
    ema_slope_pct: float        # Pente EMA en % par bougie
    atr_pct: float              # Volatilité ATR%
    allows_long: bool
    reason: str

    def to_dict(self) -> dict:
        return {
            "regime": self.regime.value,
            "confidence": round(self.confidence, 3),
            "adx": round(self.adx, 2),
            "ema_slope_pct": round(self.ema_slope_pct, 4),
            "atr_pct": round(self.atr_pct, 4),
            "allows_long": self.allows_long,
            "reason": self.reason,
        }


class MarketRegimeFilter:
    """
    Filtre de régime de marché.

    Empêche le bot de trader dans des conditions défavorables.
    Doit être appelé AVANT la génération de signal pour valider
    que le contexte macro est favorable.

    Exemple:
        regime_filter = MarketRegimeFilter()
        result = regime_filter.analyze(df, ema_period=50)
        if result.allows_long:
            # Procéder à l'évaluation du signal
    """

    # ─── Seuils ADX ──────────────────────────────────────────────
    ADX_TRENDING_THRESHOLD = 25.0    # ADX > 25 = marché en tendance
    ADX_STRONG_TREND = 40.0          # ADX > 40 = forte tendance
    ADX_PERIOD = 14

    # ─── Seuils pente EMA ─────────────────────────────────────────
    SLOPE_BULLISH_THRESHOLD = 0.02   # +0.02% par bougie = tendance haussière
    SLOPE_BEARISH_THRESHOLD = -0.02  # -0.02% par bougie = tendance baissière
    SLOPE_LOOKBACK = 5               # Nombre de bougies pour calculer la pente

    # ─── Seuils volatilité ────────────────────────────────────────
    ATR_HIGH_VOL_THRESHOLD = 3.0     # ATR > 3% = très volatile

    def analyze(
        self,
        df: pd.DataFrame,
        ema_period: int = 50,
    ) -> RegimeResult:
        """
        Analyse le régime de marché sur les données OHLCV.

        Args:
            df: DataFrame OHLCV avec indicateurs déjà calculés (add_all)
            ema_period: Période de l'EMA de référence

        Returns:
            RegimeResult avec régime, confiance et autorisation de trade
        """
        if df.empty or len(df) < self.ADX_PERIOD + 10:
            return RegimeResult(
                regime=Regime.UNKNOWN,
                confidence=0.0,
                adx=0.0,
                ema_slope_pct=0.0,
                atr_pct=0.0,
                allows_long=False,
                reason="Données insuffisantes pour analyser le régime",
            )

        # ─── 1. ADX via pandas_ta ────────────────────────────────
        adx_val = self._get_adx(df)

        # ─── 2. Pente de l'EMA50 ─────────────────────────────────
        slope_pct = self._get_ema_slope(df, ema_period)

        # ─── 3. ATR% (volatilité) ────────────────────────────────
        atr_pct = float(df["atr_pct"].iloc[-2]) if "atr_pct" in df.columns else 1.0
        if pd.isna(atr_pct):
            atr_pct = 1.0

        # ─── 4. Classification du régime ─────────────────────────
        return self._classify(adx_val, slope_pct, atr_pct)

    def _get_adx(self, df: pd.DataFrame) -> float:
        """Calcule l'ADX (Average Directional Index)."""
        try:
            adx_data = ta.adx(
                df["high"], df["low"], df["close"],
                length=self.ADX_PERIOD
            )
            if adx_data is not None and not adx_data.empty:
                # La colonne ADX est la première colonne du résultat
                adx_col = [c for c in adx_data.columns if c.startswith("ADX_")]
                if adx_col:
                    val = adx_data[adx_col[0]].iloc[-2]
                    return float(val) if not pd.isna(val) else 0.0
        except Exception as e:
            logger.debug("ADX calcul impossible: {}", str(e))
        return 0.0

    def _get_ema_slope(self, df: pd.DataFrame, ema_period: int) -> float:
        """
        Calcule la pente de l'EMA sur N bougies en %.

        Un slope positif = EMA monte = tendance haussière.
        Un slope négatif = EMA descend = tendance baissière.
        """
        ema_col = f"ema_{ema_period}"
        if ema_col not in df.columns:
            return 0.0

        ema_series = df[ema_col].dropna()
        if len(ema_series) < self.SLOPE_LOOKBACK + 2:
            return 0.0

        # Pente = (EMA_actuelle - EMA_N_bougies_avant) / EMA_N_bougies_avant / N * 100
        ema_now = float(ema_series.iloc[-2])
        ema_past = float(ema_series.iloc[-2 - self.SLOPE_LOOKBACK])

        if ema_past == 0:
            return 0.0

        slope_pct = ((ema_now - ema_past) / ema_past / self.SLOPE_LOOKBACK) * 100
        return round(slope_pct, 6)

    def _classify(
        self,
        adx: float,
        slope_pct: float,
        atr_pct: float,
    ) -> RegimeResult:
        """
        Classifie le régime à partir des indicateurs calculés.

        Logique de décision :
        - TREND_UP   : ADX > 25 ET slope > +0.02% ET ATR raisonnable
        - TREND_DOWN : ADX > 25 ET slope < -0.02%
        - RANGE      : ADX < 25 OU slope trop faible
        """
        reasons = []
        score = 0.0

        # ─── Évaluation ADX ──────────────────────────────────────
        if adx >= self.ADX_STRONG_TREND:
            score += 0.4
            reasons.append(f"ADX fort ({adx:.1f} > {self.ADX_STRONG_TREND})")
        elif adx >= self.ADX_TRENDING_THRESHOLD:
            score += 0.25
            reasons.append(f"ADX tendance ({adx:.1f} > {self.ADX_TRENDING_THRESHOLD})")
        else:
            reasons.append(f"ADX faible ({adx:.1f} < {self.ADX_TRENDING_THRESHOLD}) → RANGE probable")

        # ─── Évaluation pente EMA ─────────────────────────────────
        if slope_pct >= self.SLOPE_BULLISH_THRESHOLD:
            score += 0.35
            reasons.append(f"EMA monte ({slope_pct:+.3f}% / bougie)")
        elif slope_pct <= self.SLOPE_BEARISH_THRESHOLD:
            score += 0.15  # ADX peut être fort en baisse aussi
            reasons.append(f"EMA descend ({slope_pct:+.3f}% / bougie) → baissier")
        else:
            reasons.append(f"EMA plate ({slope_pct:+.4f}% / bougie) → RANGE")

        # ─── Filtre volatilité ────────────────────────────────────
        if atr_pct > self.ATR_HIGH_VOL_THRESHOLD:
            score -= 0.15
            reasons.append(f"⚠️ Haute volatilité (ATR {atr_pct:.2f}%) → pénalité")

        # ─── Décision finale ─────────────────────────────────────
        is_trending = adx >= self.ADX_TRENDING_THRESHOLD
        is_bullish = slope_pct >= self.SLOPE_BULLISH_THRESHOLD
        is_bearish = slope_pct <= self.SLOPE_BEARISH_THRESHOLD

        if is_trending and is_bullish:
            regime = Regime.TREND_UP
            allows_long = True
        elif is_trending and is_bearish:
            regime = Regime.TREND_DOWN
            allows_long = False
        else:
            regime = Regime.RANGE
            allows_long = False

        confidence = min(max(score, 0.0), 1.0)

        reason_str = " | ".join(reasons)
        logger.debug(
            "🌍 Régime: {} (conf: {:.0f}%) | ADX: {:.1f} | Slope: {:+.4f}%",
            regime.value, confidence * 100, adx, slope_pct
        )

        return RegimeResult(
            regime=regime,
            confidence=confidence,
            adx=adx,
            ema_slope_pct=slope_pct,
            atr_pct=atr_pct,
            allows_long=allows_long,
            reason=reason_str,
        )
