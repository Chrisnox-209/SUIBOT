"""
Gestionnaire du risque et des protections du capital.
Valide chaque décision de trading avant exécution.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from loguru import logger

from app.core.config import Settings
from app.core.utils import calculate_position_size, now_utc
from app.data.database import Database


class RiskManager:
    """
    Gardien du capital - protège le portefeuille à chaque étape.

    Règles implémentées :
    1. Risque max 1% du portefeuille par trade
    2. Stop Loss obligatoire (aucune entrée sans SL)
    3. Coupe automatique après X pertes consécutives
    4. Pause après drawdown important
    5. Limite de trades par jour
    6. Cooldown entre deux trades
    7. Calcul automatique de la taille de position

    Exemple:
        risk = RiskManager(settings, db)
        if risk.can_trade(balance):
            qty = risk.calculate_position_size(balance, price)
    """

    def __init__(self, settings: Settings, db: Database) -> None:
        self.settings = settings
        self.db = db
        self._last_trade_time: Optional[datetime] = None
        self._trading_suspended: bool = False
        self._suspension_reason: str = ""

    # ─── Vérifications d'autorisation ─────────────────────────────

    def can_trade(
        self,
        balance: float,
        current_price: float,
        mode: str = "PAPER",
    ) -> tuple[bool, str]:
        """
        Vérifie si un trade peut être ouvert.

        Effectue toutes les vérifications de risque dans l'ordre.
        Retourne (True, "") si autorisé, (False, "raison") sinon.

        Args:
            balance: Solde disponible
            current_price: Prix actuel du marché
            mode: Mode de trading (PAPER/REAL)

        Returns:
            Tuple (autorisé: bool, raison: str)
        """
        # ─── 1. Suspension manuelle ──────────────────────────────
        if self._trading_suspended:
            return False, f"🔴 Trading suspendu: {self._suspension_reason}"

        # ─── 2. Balance minimale ─────────────────────────────────
        min_balance = 5.0  # 5 USDT minimum
        if balance < min_balance:
            return False, f"💸 Balance insuffisante ({balance:.2f} USDT < {min_balance} USDT)"

        # ─── 3. Limite quotidienne ───────────────────────────────
        daily_trades = self.db.get_daily_trade_count(mode=mode)
        if daily_trades >= self.settings.max_daily_trades:
            return False, (
                f"📅 Limite quotidienne atteinte "
                f"({daily_trades}/{self.settings.max_daily_trades} trades)"
            )

        # ─── 4. Cooldown entre trades ────────────────────────────
        if self._last_trade_time:
            elapsed = now_utc() - self._last_trade_time
            cooldown = timedelta(minutes=self.settings.cooldown_minutes)
            if elapsed < cooldown:
                remaining = cooldown - elapsed
                mins = int(remaining.total_seconds() / 60)
                secs = int(remaining.total_seconds() % 60)
                return False, f"⏳ Cooldown actif ({mins}m{secs}s restant)"

        # ─── 5. Pertes consécutives ──────────────────────────────
        consecutive_losses = self.db.get_consecutive_losses(mode=mode)
        if consecutive_losses >= self.settings.max_consecutive_losses:
            self.suspend_trading(
                f"Pause après {consecutive_losses} pertes consécutives"
            )
            return False, (
                f"🛑 Trop de pertes consécutives ({consecutive_losses}) - "
                f"Trading suspendu 4h"
            )

        # ─── 6. Drawdown maximum ─────────────────────────────────
        initial = self.settings.paper_initial_balance
        portfolio_pnl_pct = ((balance - initial) / initial) * 100
        if portfolio_pnl_pct < -self.settings.max_drawdown_pct:
            self.suspend_trading(
                f"Drawdown max atteint ({portfolio_pnl_pct:.1f}%)"
            )
            return False, (
                f"📉 Drawdown maximum atteint ({portfolio_pnl_pct:.1f}% < "
                f"-{self.settings.max_drawdown_pct}%) - Trading suspendu"
            )

        return True, ""

    def calculate_position_size(
        self,
        balance: float,
        entry_price: float,
    ) -> float:
        """
        Calcule la taille de position basée sur le risque.

        Utilise la formule : Taille = (Balance × Risk%) / (SL% × Prix)

        Exemple avec 100 USDT, 1% risque, 1.5% SL, prix 1.5 USDT :
        Risque = 100 × 0.01 = 1 USDT
        Taille = 1 / (0.015 × 1.5) = 44.4 SUI

        Args:
            balance: Solde disponible en USDT
            entry_price: Prix d'entrée estimé

        Returns:
            Quantité à acheter (unités de la paire de base)
        """
        qty = calculate_position_size(
            balance=balance,
            risk_pct=self.settings.max_risk_per_trade_pct,
            entry_price=entry_price,
            stop_loss_pct=self.settings.stop_loss_pct,
            leverage=self.settings.leverage,
        )

        # ─── Vérification que le montant est raisonnable ─────────
        position_value = qty * entry_price
        max_position_value = balance * 0.95  # Max 95% du capital

        if position_value > max_position_value:
            qty = max_position_value / entry_price

        logger.debug(
            "📐 Taille position calculée: {:.4f} {} (valeur: {:.2f} USDT, "
            "risque: {:.1f}% du portefeuille)",
            qty,
            self.settings.symbol.split("/")[0],
            qty * entry_price,
            self.settings.max_risk_per_trade_pct,
        )

        return round(qty, 6)

    def estimate_fees(self, position_value: float) -> float:
        """
        Estime les frais totaux (entrée + sortie).

        Args:
            position_value: Valeur de la position en USDT

        Returns:
            Frais totaux estimés en USDT
        """
        from app.core.constants import DEFAULT_TAKER_FEE
        return position_value * DEFAULT_TAKER_FEE * 2  # Entrée + sortie

    def validate_sl_tp(
        self,
        entry_price: float,
        stop_loss_pct: float,
        take_profit_pct: float,
    ) -> tuple[bool, str]:
        """
        Valide les paramètres SL/TP.

        Règles :
        - SL > 0 (obligatoire)
        - TP > SL (ratio R/R > 1)
        - SL pas trop large (max 5%)

        Args:
            entry_price: Prix d'entrée
            stop_loss_pct: SL en %
            take_profit_pct: TP en %

        Returns:
            (valide: bool, message: str)
        """
        if stop_loss_pct <= 0:
            return False, "❌ Stop Loss est OBLIGATOIRE et doit être > 0%"

        if take_profit_pct <= 0:
            return False, "❌ Take Profit doit être > 0%"

        if take_profit_pct <= stop_loss_pct:
            return False, (
                f"❌ Take Profit ({take_profit_pct}%) doit être > Stop Loss ({stop_loss_pct}%)"
            )

        if stop_loss_pct > 5.0:
            return False, f"⚠️ Stop Loss très large ({stop_loss_pct}%) - Risque de perte importante"

        rr_ratio = take_profit_pct / stop_loss_pct
        if rr_ratio < 1.5:
            return False, (
                f"⚠️ Ratio R/R faible ({rr_ratio:.1f}). "
                "Recommandé : ≥ 1.5 (ex: SL 1.5% / TP 3%)"
            )

        return True, f"✅ SL/TP valides | Ratio R/R: {rr_ratio:.1f}"

    # ─── Gestion des états ────────────────────────────────────────

    def record_trade_executed(self) -> None:
        """Enregistre qu'un trade vient d'être exécuté (pour le cooldown)."""
        self._last_trade_time = now_utc()

    def suspend_trading(self, reason: str) -> None:
        """Suspend le trading avec une raison."""
        self._trading_suspended = True
        self._suspension_reason = reason
        logger.warning("🛑 Trading SUSPENDU: {}", reason)

    def resume_trading(self) -> None:
        """Reprend le trading après une suspension."""
        self._trading_suspended = False
        self._suspension_reason = ""
        logger.info("✅ Trading REPRIS")

    @property
    def is_suspended(self) -> bool:
        """True si le trading est suspendu."""
        return self._trading_suspended

    @property
    def suspension_reason(self) -> str:
        """Raison de la suspension."""
        return self._suspension_reason

    def get_risk_summary(self, balance: float, entry_price: float) -> dict:
        """
        Génère un résumé des paramètres de risque.

        Utile pour affichage pédagogique dans l'interface.

        Returns:
            Dict avec tous les paramètres de risque calculés
        """
        qty = self.calculate_position_size(balance, entry_price)
        position_value = qty * entry_price
        sl_price = entry_price * (1 - self.settings.stop_loss_pct / 100)
        tp_price = entry_price * (1 + self.settings.take_profit_pct / 100)
        max_loss = position_value * (self.settings.stop_loss_pct / 100)
        max_gain = position_value * (self.settings.take_profit_pct / 100)
        fees_estimate = self.estimate_fees(position_value)

        return {
            "quantity": qty,
            "position_value": position_value,
            "sl_price": sl_price,
            "tp_price": tp_price,
            "max_loss_usdt": max_loss,
            "max_gain_usdt": max_gain,
            "fees_estimate": fees_estimate,
            "risk_pct": self.settings.max_risk_per_trade_pct,
            "rr_ratio": self.settings.take_profit_pct / self.settings.stop_loss_pct,
            "leverage": self.settings.leverage,
        }
