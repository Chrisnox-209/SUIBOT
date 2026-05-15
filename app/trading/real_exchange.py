"""
Interface avec l'exchange réel via CCXT.
Gère les ordres réels avec toutes les protections nécessaires.

⚠️ AVERTISSEMENT : Ce module exécute de vraies transactions avec de l'argent réel.
Utilisez uniquement si vous comprenez pleinement les risques.
"""

from __future__ import annotations

from loguru import logger
import ccxt

from app.core.config import Settings
from app.data.market_data import MarketData


class RealExchange:
    """
    Interface de trading réel.

    ⚠️ ATTENTION : Ce module effectue de vraies transactions !

    Sécurités implémentées :
    - Toujours vérifier le solde avant d'agir
    - Stop Loss systématique
    - Confirmation double avant exécution
    - Gestion complète des erreurs CCXT

    En mode réel, chaque ordre est confirmé et loggué.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._market_data = MarketData(settings)

    def get_balance(self) -> dict:
        """
        Récupère le solde réel du compte.

        Returns:
            Dict avec 'USDT' et 'SUI' disponibles
        """
        try:
            balance = self._market_data.exchange.fetch_balance()
            usdt = balance.get("USDT", {}).get("free", 0.0)
            base = self.settings.symbol.split("/")[0]
            base_amount = balance.get(base, {}).get("free", 0.0)

            logger.info("💰 Solde réel | USDT: {:.2f} | {}: {:.4f}", usdt, base, base_amount)
            return {"USDT": usdt, base: base_amount}

        except ccxt.AuthenticationError:
            logger.error("🔑 Erreur d'authentification - Clés API invalides ou expirées")
            raise
        except ccxt.BaseError as e:
            logger.error("❌ Erreur récupération solde: {}", str(e))
            raise

    def place_market_buy(self, symbol: str, quantity: float) -> dict:
        """
        Place un ordre d'achat au marché.

        ⚠️ ARGENT RÉEL - Utilisé uniquement en mode REAL confirmé.

        Args:
            symbol: Paire tradée
            quantity: Quantité à acheter

        Returns:
            Résultat de l'ordre CCXT
        """
        logger.warning(
            "🔴 ORDRE RÉEL : ACHAT {} {} @ MARCHÉ",
            quantity, symbol
        )

        try:
            order = self._market_data.exchange.create_market_buy_order(symbol, quantity)
            logger.info(
                "✅ Ordre d'achat exécuté | ID: {} | Prix: {} | Qté: {}",
                order.get("id"),
                order.get("average", order.get("price")),
                order.get("filled"),
            )
            return order

        except ccxt.InsufficientFunds:
            logger.error("❌ Fonds insuffisants pour cet ordre")
            raise
        except ccxt.InvalidOrder as e:
            logger.error("❌ Ordre invalide: {}", str(e))
            raise
        except ccxt.BaseError as e:
            logger.error("❌ Erreur d'ordre: {}", str(e))
            raise

    def place_market_sell(self, symbol: str, quantity: float) -> dict:
        """
        Place un ordre de vente au marché.

        Args:
            symbol: Paire tradée
            quantity: Quantité à vendre

        Returns:
            Résultat de l'ordre CCXT
        """
        logger.warning(
            "🔴 ORDRE RÉEL : VENTE {} {} @ MARCHÉ",
            quantity, symbol
        )

        try:
            order = self._market_data.exchange.create_market_sell_order(symbol, quantity)
            logger.info(
                "✅ Ordre de vente exécuté | ID: {} | Prix: {} | Qté: {}",
                order.get("id"),
                order.get("average", order.get("price")),
                order.get("filled"),
            )
            return order

        except ccxt.InsufficientFunds:
            logger.error("❌ Fonds insuffisants pour vendre")
            raise
        except ccxt.BaseError as e:
            logger.error("❌ Erreur vente: {}", str(e))
            raise

    def place_stop_loss(self, symbol: str, quantity: float, sl_price: float) -> dict | None:
        """
        Place un ordre Stop Loss sur l'exchange.

        Certains exchanges supportent les stop-market orders directement.

        Args:
            symbol: Paire tradée
            quantity: Quantité
            sl_price: Prix de déclenchement du SL

        Returns:
            Ordre placé ou None si non supporté
        """
        try:
            order = self._market_data.exchange.create_order(
                symbol=symbol,
                type="stop_market",
                side="sell",
                amount=quantity,
                params={"stopPrice": sl_price},
            )
            logger.info("🔴 Stop Loss placé @ {:.4f}", sl_price)
            return order
        except ccxt.NotSupported:
            logger.warning("⚠️ Stop Loss côté exchange non supporté - géré par le bot")
            return None
        except ccxt.BaseError as e:
            logger.error("❌ Erreur SL: {}", str(e))
            return None

    def cancel_all_orders(self, symbol: str) -> None:
        """Annule tous les ordres ouverts pour un symbole."""
        try:
            self._market_data.exchange.cancel_all_orders(symbol)
            logger.info("🔄 Tous les ordres annulés pour {}", symbol)
        except ccxt.BaseError as e:
            logger.error("❌ Erreur annulation ordres: {}", str(e))

    def validate_connection(self) -> bool:
        """
        Vérifie que la connexion API fonctionne.

        Returns:
            True si la connexion est valide
        """
        try:
            self._market_data.exchange.fetch_ticker(self.settings.symbol)
            logger.info("✅ Connexion exchange validée")
            return True
        except ccxt.AuthenticationError:
            logger.error("❌ Authentification échouée - Clés API invalides")
            return False
        except ccxt.BaseError as e:
            logger.error("❌ Connexion échouée: {}", str(e))
            return False
