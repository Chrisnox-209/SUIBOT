"""
Gestion des données de marché via CCXT.
Récupération des bougies OHLCV et du ticker en temps réel.
"""

from __future__ import annotations

import time
from typing import Any

import ccxt
import pandas as pd
from loguru import logger
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.core.config import Settings
from app.core.constants import OHLCV_COLUMNS
from app.core.utils import ohlcv_to_dataframe


class MarketData:
    """
    Interface avec l'exchange via CCXT.

    Gère :
    - La connexion à l'exchange
    - La récupération des bougies OHLCV
    - Le ticker temps réel
    - Le carnet d'ordres (order book)
    - La gestion des erreurs et retries

    Exemple d'utilisation :
        market = MarketData(settings)
        df = market.get_ohlcv("SUI/USDT", "15m", limit=200)
        ticker = market.get_ticker("SUI/USDT")
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._exchange: ccxt.Exchange | None = None
        self._last_ticker: dict | None = None
        self._last_fetch_time: float = 0
        self._ticker_cache_ttl: float = 5.0  # Cache ticker 5 secondes

    def _create_exchange(self) -> ccxt.Exchange:
        """
        Crée et configure l'instance CCXT.

        En mode PAPER : connexion publique sans authentification.
        En mode REAL  : connexion avec clés API.
        """
        exchange_class = getattr(ccxt, self.settings.exchange_id, None)
        if exchange_class is None:
            raise ValueError(f"Exchange '{self.settings.exchange_id}' non supporté par CCXT")

        params: dict[str, Any] = {
            "enableRateLimit": True,   # Respect des rate limits
            "timeout": 30000,          # Timeout 30 secondes
            "options": {
                "defaultType": "spot",
            },
        }

        # En mode réel, ajouter les clés API
        if self.settings.is_real_mode:
            params["apiKey"] = self.settings.api_key
            params["secret"] = self.settings.api_secret
            logger.info("📡 Exchange {} initialisé en mode RÉEL", self.settings.exchange_id)
        else:
            logger.info("📡 Exchange {} initialisé en mode PUBLIC (paper trading)", self.settings.exchange_id)

        return exchange_class(params)

    @property
    def exchange(self) -> ccxt.Exchange:
        """Retourne l'exchange, le crée si nécessaire (lazy init)."""
        if self._exchange is None:
            self._exchange = self._create_exchange()
        return self._exchange

    def reconnect(self) -> None:
        """Force la reconnexion à l'exchange."""
        self._exchange = None
        logger.info("🔄 Reconnexion à l'exchange...")

    @retry(
        retry=retry_if_exception_type((ccxt.NetworkError, ccxt.RequestTimeout)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def get_ohlcv(
        self,
        symbol: str | None = None,
        timeframe: str | None = None,
        limit: int = 200,
        since: int | None = None,
    ) -> pd.DataFrame:
        """
        Récupère les bougies OHLCV depuis l'exchange.

        Utilise les vrais prix du marché même en mode PAPER.

        Args:
            symbol: Paire (défaut: config)
            timeframe: Timeframe (défaut: config)
            limit: Nombre de bougies à récupérer
            since: Timestamp de départ en ms (optionnel)

        Returns:
            DataFrame avec colonnes OHLCV et index datetime UTC

        Raises:
            ccxt.BaseError: Erreur exchange
        """
        sym = symbol or self.settings.symbol
        tf = timeframe or self.settings.timeframe

        try:
            raw = self.exchange.fetch_ohlcv(sym, timeframe=tf, limit=limit, since=since)

            if not raw:
                logger.warning("⚠️ Aucune donnée OHLCV reçue pour {}/{}", sym, tf)
                return pd.DataFrame(columns=OHLCV_COLUMNS)

            df = ohlcv_to_dataframe(raw)
            logger.debug("📊 {} bougies récupérées pour {}/{}", len(df), sym, tf)
            return df

        except ccxt.BadSymbol:
            logger.error("❌ Symbole '{}' non reconnu par {}", sym, self.settings.exchange_id)
            raise
        except ccxt.RateLimitExceeded:
            logger.warning("⏳ Rate limit atteint, attente...")
            time.sleep(60)
            raise
        except ccxt.ExchangeNotAvailable:
            logger.error("🔴 Exchange indisponible")
            raise
        except ccxt.AuthenticationError:
            logger.error("🔑 Erreur d'authentification - Vérifiez vos clés API")
            raise

    @retry(
        retry=retry_if_exception_type((ccxt.NetworkError, ccxt.RequestTimeout)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=5),
        reraise=True,
    )
    def get_ticker(self, symbol: str | None = None) -> dict:
        """
        Récupère le ticker temps réel (prix, volume, bid, ask).

        Utilise un cache de 5 secondes pour éviter les appels excessifs.

        Args:
            symbol: Paire (défaut: config)

        Returns:
            Dict avec last, bid, ask, volume, change, etc.
        """
        sym = symbol or self.settings.symbol
        now = time.time()

        # Cache ticker
        if self._last_ticker and (now - self._last_fetch_time) < self._ticker_cache_ttl:
            return self._last_ticker

        try:
            ticker = self.exchange.fetch_ticker(sym)
            self._last_ticker = ticker
            self._last_fetch_time = now
            return ticker
        except ccxt.BaseError as e:
            logger.warning("⚠️ Impossible de récupérer le ticker: {}", str(e))
            if self._last_ticker:
                return self._last_ticker  # Retourner le cache en cas d'erreur
            return {"last": 0, "bid": 0, "ask": 0, "baseVolume": 0}

    def get_current_price(self, symbol: str | None = None) -> float:
        """
        Retourne le dernier prix connu.

        Args:
            symbol: Paire (défaut: config)

        Returns:
            Prix actuel en USDT
        """
        ticker = self.get_ticker(symbol)
        return float(ticker.get("last", 0))

    def get_spread(self, symbol: str | None = None) -> float:
        """
        Calcule le spread bid/ask en pourcentage.

        Returns:
            Spread en % (ex: 0.05 pour 0.05%)
        """
        ticker = self.get_ticker(symbol)
        bid = float(ticker.get("bid", 0))
        ask = float(ticker.get("ask", 0))

        if bid <= 0 or ask <= 0:
            return 0.0

        return ((ask - bid) / bid) * 100

    def get_order_book(self, symbol: str | None = None, limit: int = 5) -> dict:
        """
        Récupère le carnet d'ordres.

        Args:
            symbol: Paire (défaut: config)
            limit: Profondeur du carnet

        Returns:
            Dict avec bids et asks
        """
        sym = symbol or self.settings.symbol
        try:
            return self.exchange.fetch_order_book(sym, limit=limit)
        except ccxt.BaseError as e:
            logger.warning("⚠️ Erreur order book: {}", str(e))
            return {"bids": [], "asks": []}

    def get_historical_ohlcv(
        self,
        symbol: str | None = None,
        timeframe: str = "15m",
        days: int = 30,
    ) -> pd.DataFrame:
        """
        Récupère un historique de données pour le backtesting.

        Args:
            symbol: Paire (défaut: config)
            timeframe: Timeframe
            days: Nombre de jours d'historique

        Returns:
            DataFrame OHLCV
        """
        sym = symbol or self.settings.symbol

        # Calcul du timestamp de début
        from app.core.utils import dt_to_timestamp_ms, now_utc
        from datetime import timedelta

        since_dt = now_utc() - timedelta(days=days)
        since_ms = dt_to_timestamp_ms(since_dt)

        all_candles = []
        while True:
            try:
                candles = self.exchange.fetch_ohlcv(
                    sym, timeframe=timeframe, since=since_ms, limit=500
                )
                if not candles:
                    break

                all_candles.extend(candles)
                last_ts = candles[-1][0]

                if last_ts >= dt_to_timestamp_ms(now_utc()):
                    break

                since_ms = last_ts + 1
                time.sleep(self.exchange.rateLimit / 1000)  # Respecter rate limit

            except ccxt.BaseError as e:
                logger.error("❌ Erreur lors de la récupération historique: {}", str(e))
                break

        if not all_candles:
            return pd.DataFrame(columns=OHLCV_COLUMNS)

        df = ohlcv_to_dataframe(all_candles)
        # Dédoublonnage
        df = df[~df.index.duplicated(keep="last")]
        logger.info("📈 {} bougies historiques récupérées pour {} ({} jours)", len(df), sym, days)
        return df

    def validate_symbol(self, symbol: str) -> bool:
        """
        Vérifie si un symbole est disponible sur l'exchange.

        Args:
            symbol: Paire à vérifier

        Returns:
            True si disponible
        """
        try:
            markets = self.exchange.load_markets()
            return symbol in markets
        except ccxt.BaseError:
            return False
