"""
Calcul des indicateurs techniques avec pandas_ta.
Module centralisé pour tous les calculs d'indicateurs.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pandas_ta as ta
from loguru import logger


class Indicators:
    """
    Calcul des indicateurs techniques.

    Utilise pandas_ta pour tous les calculs.
    Tous les indicateurs sont ajoutés comme colonnes au DataFrame.

    Exemple:
        indicators = Indicators()
        df = indicators.add_all(df, ema_period=50)
    """

    @staticmethod
    def add_ema(df: pd.DataFrame, period: int = 50, column: str = "close") -> pd.DataFrame:
        """
        Ajoute une EMA au DataFrame.

        L'EMA (Exponential Moving Average) est une moyenne mobile qui donne
        plus de poids aux prix récents. Elle est plus réactive que la SMA
        et idéale pour identifier la tendance principale.

        Args:
            df: DataFrame OHLCV
            period: Période de l'EMA (ex: 50 = 50 bougies)
            column: Colonne source (défaut: 'close')

        Returns:
            DataFrame avec colonne f'ema_{period}'
        """
        if len(df) < period:
            logger.warning("⚠️ Pas assez de données pour EMA_{} ({} bougies)", period, len(df))
            df[f"ema_{period}"] = np.nan
            return df

        df[f"ema_{period}"] = ta.ema(df[column], length=period)
        return df

    @staticmethod
    def add_rsi(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
        """
        Ajoute le RSI (Relative Strength Index).

        Le RSI mesure la vitesse et l'amplitude des mouvements de prix.
        Valeurs : 0-100. > 70 = suracheté, < 30 = survendu.

        Args:
            df: DataFrame OHLCV
            period: Période (défaut: 14)

        Returns:
            DataFrame avec colonne 'rsi'
        """
        if len(df) < period:
            df["rsi"] = np.nan
            return df

        df["rsi"] = ta.rsi(df["close"], length=period)
        return df

    @staticmethod
    def add_volume_sma(df: pd.DataFrame, period: int = 20) -> pd.DataFrame:
        """
        Ajoute la moyenne mobile du volume.

        Utilisée pour filtrer les signaux sur faible volume.
        Un volume > 1.5x la moyenne = signal de confiance.

        Args:
            df: DataFrame OHLCV
            period: Période de la moyenne

        Returns:
            DataFrame avec colonnes 'volume_sma' et 'volume_ratio'
        """
        if len(df) < period:
            df["volume_sma"] = np.nan
            df["volume_ratio"] = np.nan
            return df

        df["volume_sma"] = df["volume"].rolling(period).mean()
        df["volume_ratio"] = df["volume"] / df["volume_sma"]
        return df

    @staticmethod
    def add_atr(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
        """
        Ajoute l'ATR (Average True Range).

        L'ATR mesure la volatilité du marché.
        Utile pour dimensionner les stops et les positions.

        Args:
            df: DataFrame OHLCV
            period: Période

        Returns:
            DataFrame avec colonnes 'atr' et 'atr_pct'
        """
        if len(df) < period:
            df["atr"] = np.nan
            df["atr_pct"] = np.nan
            return df

        atr = ta.atr(df["high"], df["low"], df["close"], length=period)
        df["atr"] = atr
        df["atr_pct"] = (atr / df["close"]) * 100
        return df

    @staticmethod
    def add_bollinger_bands(df: pd.DataFrame, period: int = 20, std: float = 2.0) -> pd.DataFrame:
        """
        Ajoute les Bandes de Bollinger.

        Les bandes mesurent la volatilité autour d'une moyenne.
        Prix proche de la bande supérieure = potentiellement suracheté.

        Args:
            df: DataFrame OHLCV
            period: Période (défaut: 20)
            std: Nombre d'écarts-types (défaut: 2)

        Returns:
            DataFrame avec colonnes 'bb_upper', 'bb_mid', 'bb_lower', 'bb_width'
        """
        if len(df) < period:
            df["bb_upper"] = np.nan
            df["bb_mid"] = np.nan
            df["bb_lower"] = np.nan
            df["bb_width"] = np.nan
            return df

        bb = ta.bbands(df["close"], length=period, std=std)
        if bb is not None:
            df["bb_upper"] = bb.iloc[:, 0]
            df["bb_mid"] = bb.iloc[:, 1]
            df["bb_lower"] = bb.iloc[:, 2]
            df["bb_width"] = (df["bb_upper"] - df["bb_lower"]) / df["bb_mid"] * 100
        return df

    @staticmethod
    def add_macd(df: pd.DataFrame, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
        """
        Ajoute le MACD (Moving Average Convergence Divergence).

        Args:
            df: DataFrame OHLCV
            fast: Période EMA rapide (défaut: 12)
            slow: Période EMA lente (défaut: 26)
            signal: Période signal (défaut: 9)

        Returns:
            DataFrame avec colonnes 'macd', 'macd_signal', 'macd_hist'
        """
        if len(df) < slow:
            df["macd"] = np.nan
            df["macd_signal"] = np.nan
            df["macd_hist"] = np.nan
            return df

        macd_data = ta.macd(df["close"], fast=fast, slow=slow, signal=signal)
        if macd_data is not None:
            df["macd"] = macd_data.iloc[:, 0]
            df["macd_signal"] = macd_data.iloc[:, 1]
            df["macd_hist"] = macd_data.iloc[:, 2]
        return df

    @staticmethod
    def add_adx(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
        """
        Ajoute l'ADX (Average Directional Index).

        L'ADX mesure la force d'une tendance, quelle que soit sa direction.
        > 20 ou 25 = tendance forte, < 15 ou 20 = range/marché sans direction.

        Args:
            df: DataFrame OHLCV
            period: Période (défaut: 14)

        Returns:
            DataFrame avec colonnes 'adx', 'dmp', 'dmn'
        """
        if len(df) < period * 2:
            df["adx"] = np.nan
            df["dmp"] = np.nan
            df["dmn"] = np.nan
            return df

        adx_data = ta.adx(df["high"], df["low"], df["close"], length=period)
        if adx_data is not None:
            # pandas_ta retourne ADX_14, DMP_14, DMN_14
            df["adx"] = adx_data.iloc[:, 0]
            df["dmp"] = adx_data.iloc[:, 1]
            df["dmn"] = adx_data.iloc[:, 2]
        return df

    @classmethod
    def add_all(cls, df: pd.DataFrame, ema_period: int = 50) -> pd.DataFrame:
        """
        Calcule tous les indicateurs nécessaires à la stratégie.

        Cette méthode est l'entrée principale pour préparer les données.
        Elle doit être appelée UNIQUEMENT sur des bougies clôturées.

        Args:
            df: DataFrame OHLCV brut
            ema_period: Période EMA principale de la stratégie

        Returns:
            DataFrame enrichi avec tous les indicateurs
        """
        if df.empty or len(df) < 2:
            logger.warning("⚠️ DataFrame vide ou insuffisant pour calculer les indicateurs")
            return df

        df = df.copy()

        # EMA principale (stratégie)
        df = cls.add_ema(df, period=ema_period)

        # EMA courte pour confirmation tendance
        df = cls.add_ema(df, period=20)

        # Volume moyen (filtre signal)
        df = cls.add_volume_sma(df, period=20)

        # ATR pour la volatilité
        df = cls.add_atr(df, period=14)

        # RSI pour conditions de surachat/survente
        df = cls.add_rsi(df, period=14)

        # ADX pour la détection de régime de marché (Trend vs Range)
        df = cls.add_adx(df, period=14)

        # ─── Bougie haussière/baissière ─────────────────────────
        df["is_bullish"] = df["close"] > df["open"]
        df["is_bearish"] = df["close"] < df["open"]

        # ─── Corps de bougie ────────────────────────────────────
        df["body_size"] = abs(df["close"] - df["open"])
        df["body_pct"] = (df["body_size"] / df["open"]) * 100

        # ─── Distance au EMA en % ───────────────────────────────
        ema_col = f"ema_{ema_period}"
        if ema_col in df.columns:
            df["ema_distance_pct"] = ((df["close"] - df[ema_col]) / df[ema_col]) * 100

        logger.debug("✅ Indicateurs calculés sur {} bougies", len(df))
        return df

    @staticmethod
    def detect_pullback_to_ema(
        df: pd.DataFrame,
        ema_period: int = 50,
        tolerance_pct: float = 0.5,
    ) -> pd.Series:
        """
        Détecte les pullbacks vers l'EMA.

        Un pullback est identifié quand le low de la bougie touche
        ou approche l'EMA (dans une tolérance configurable).

        Args:
            df: DataFrame avec EMA calculée
            ema_period: Période EMA
            tolerance_pct: Tolérance en % (le low peut être jusqu'à X% sous l'EMA)

        Returns:
            Série booléenne True = pullback détecté
        """
        ema_col = f"ema_{ema_period}"
        if ema_col not in df.columns:
            return pd.Series(False, index=df.index)

        ema = df[ema_col]
        low = df["low"]

        # Le low approche ou touche l'EMA
        upper_bound = ema * (1 + tolerance_pct / 100)
        lower_bound = ema * (1 - tolerance_pct / 100)

        pullback = (low <= upper_bound) & (low >= lower_bound)
        return pullback
