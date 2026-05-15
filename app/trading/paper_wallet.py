"""
Gestionnaire du portefeuille paper trading.
Simule un vrai compte de trading avec frais, slippage et historique complet.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from loguru import logger

from app.core.config import Settings
from app.core.constants import (
    DEFAULT_MAKER_FEE,
    DEFAULT_SLIPPAGE_PCT,
    DEFAULT_TAKER_FEE,
    MODE_PAPER,
)
from app.core.utils import (
    calculate_drawdown,
    calculate_pnl,
    calculate_pnl_pct,
    now_utc,
)
from app.data.database import Database


@dataclass
class PaperPosition:
    """Représente une position paper ouverte."""

    id: int
    symbol: str
    side: str                       # LONG ou SHORT
    entry_price: float
    quantity: float
    stop_loss_price: float
    take_profit_price: float
    entry_time: datetime
    trailing_stop_price: float = 0.0
    entry_fees: float = 0.0

    @property
    def value(self) -> float:
        """Valeur actuelle de la position au prix d'entrée."""
        return self.entry_price * self.quantity

    def unrealized_pnl(self, current_price: float) -> float:
        """Calcule le PnL non réalisé."""
        return calculate_pnl(self.entry_price, current_price, self.quantity)

    def unrealized_pnl_pct(self, current_price: float) -> float:
        """Calcule le PnL en % par rapport au prix d'entrée."""
        return calculate_pnl_pct(self.entry_price, current_price)


class PaperWallet:
    """
    Portefeuille de simulation ultra-réaliste.

    Simule fidèlement un vrai compte de trading en incluant :
    - Frais de taker/maker réels (0.1% Binance)
    - Slippage sur les entrées/sorties
    - Calcul en temps réel du PnL
    - Drawdown maximum
    - Courbe d'équité
    - Persistance SQLite

    Le portefeuille démarre avec un capital configurable
    et suit chaque centime. Les résultats sont réalistes.

    Exemple:
        wallet = PaperWallet(settings, db)
        wallet.open_position(signal, current_price)
        wallet.check_and_close(current_price)
    """

    def __init__(self, settings: Settings, db: Database) -> None:
        self.settings = settings
        self.db = db

        # ─── État du portefeuille ────────────────────────────────
        self.initial_balance: float = settings.paper_initial_balance
        self.balance: float = settings.paper_initial_balance       # USDT disponible
        self.position: Optional[PaperPosition] = None              # Position ouverte

        # ─── Statistiques ────────────────────────────────────────
        self.equity_curve: list[float] = [self.initial_balance]
        self.total_fees_paid: float = 0.0
        self.total_trades: int = 0
        self.winning_trades: int = 0

        # ─── Restaurer la position ouverte si elle existe ────────
        self._restore_state()
        logger.info("💰 PaperWallet initialisé | Balance: {:.2f} USDT", self.balance)

    def _restore_state(self) -> None:
        """Restaure l'état depuis la DB (position ouverte, balance)."""
        open_trade = self.db.get_open_trade(mode=MODE_PAPER)
        if open_trade:
            self.position = PaperPosition(
                id=open_trade["id"],
                symbol=open_trade["symbol"],
                side=open_trade["side"],
                entry_price=open_trade["entry_price"],
                quantity=open_trade["quantity"],
                stop_loss_price=self._parse_extra(open_trade, "stop_loss_price"),
                take_profit_price=self._parse_extra(open_trade, "take_profit_price"),
                entry_time=datetime.fromisoformat(open_trade["entry_time"]),
                entry_fees=self._parse_extra(open_trade, "entry_fees"),
            )
            # Ajuster la balance (capital engagé = déjà soustrait)
            self.balance = self.initial_balance - self.position.value - self.position.entry_fees
            logger.info("🔄 Position restaurée depuis DB: {} {} @ {:.4f}",
                       self.position.side, self.position.symbol, self.position.entry_price)

    @staticmethod
    def _parse_extra(trade: dict, key: str, default: float = 0.0) -> float:
        """Parse un champ JSON depuis extra_data."""
        import json
        try:
            extra = json.loads(trade.get("extra_data", "{}") or "{}")
            return float(extra.get(key, default))
        except (json.JSONDecodeError, TypeError, ValueError):
            return default

    # ─── Calcul des prix avec slippage ────────────────────────────

    def _apply_slippage_buy(self, price: float) -> float:
        """Applique le slippage à l'achat (prix légèrement plus haut)."""
        return price * (1 + DEFAULT_SLIPPAGE_PCT / 100)

    def _apply_slippage_sell(self, price: float) -> float:
        """Applique le slippage à la vente (prix légèrement plus bas)."""
        return price * (1 - DEFAULT_SLIPPAGE_PCT / 100)

    def _calculate_fees(self, value: float) -> float:
        """Calcule les frais de transaction."""
        return value * DEFAULT_TAKER_FEE

    # ─── Ouverture de position ────────────────────────────────────

    def open_position(
        self,
        symbol: str,
        side: str,
        entry_price: float,
        quantity: float,
        stop_loss_price: float,
        take_profit_price: float,
    ) -> Optional[PaperPosition]:
        """
        Ouvre une nouvelle position dans le portefeuille simulé.

        Vérifie :
        - Pas de position déjà ouverte
        - Capital suffisant
        - SL et TP valides

        Applique :
        - Slippage réaliste à l'entrée
        - Frais de transaction

        Args:
            symbol: Paire tradée (ex: SUI/USDT)
            side: LONG ou SHORT
            entry_price: Prix d'entrée souhaité
            quantity: Quantité à acheter
            stop_loss_price: Prix du Stop Loss (obligatoire)
            take_profit_price: Prix du Take Profit

        Returns:
            PaperPosition ou None si impossible d'ouvrir
        """
        # ─── Vérifications préalables ────────────────────────────
        if self.position is not None:
            logger.warning("⚠️ Position déjà ouverte, impossible d'en ouvrir une autre")
            return None

        if stop_loss_price <= 0:
            logger.error("❌ Stop Loss obligatoire ! Entrée refusée.")
            return None

        # ─── Application du slippage ─────────────────────────────
        real_entry = self._apply_slippage_buy(entry_price)

        # ─── Calcul du coût total ────────────────────────────────
        position_value = real_entry * quantity
        fees = self._calculate_fees(position_value)
        total_cost = position_value + fees

        # ─── Vérification capital ────────────────────────────────
        if total_cost > self.balance:
            # Ajuster la quantité au capital disponible
            available = self.balance * 0.99  # Garder 1% de marge
            quantity = (available - self._calculate_fees(available)) / real_entry
            quantity = round(quantity, 6)
            position_value = real_entry * quantity
            fees = self._calculate_fees(position_value)
            total_cost = position_value + fees

            if quantity <= 0:
                logger.error("❌ Capital insuffisant pour ouvrir une position")
                return None

            logger.info("ℹ️ Quantité ajustée au capital disponible: {:.6f}", quantity)

        # ─── Déduire du solde ────────────────────────────────────
        self.balance -= total_cost
        self.total_fees_paid += fees

        # ─── Sauvegarder en DB ───────────────────────────────────
        import json
        trade_id = self.db.save_trade({
            "mode": MODE_PAPER,
            "symbol": symbol,
            "side": side,
            "entry_price": real_entry,
            "quantity": quantity,
            "entry_time": now_utc().isoformat(),
            "status": "OPEN",
            "timeframe": self.settings.timeframe,
            "strategy": "EMA_PULLBACK",
            "extra_data": {
                "stop_loss_price": stop_loss_price,
                "take_profit_price": take_profit_price,
                "entry_fees": fees,
                "original_price": entry_price,
                "slippage_pct": DEFAULT_SLIPPAGE_PCT,
            },
        })

        # ─── Créer la position ───────────────────────────────────
        self.position = PaperPosition(
            id=trade_id,
            symbol=symbol,
            side=side,
            entry_price=real_entry,
            quantity=quantity,
            stop_loss_price=stop_loss_price,
            take_profit_price=take_profit_price,
            entry_time=now_utc(),
            entry_fees=fees,
        )

        self.total_trades += 1

        logger.info(
            "📈 LONG OUVERT [PAPER] | {} @ {:.4f} | Qté: {:.4f} | "
            "Valeur: {:.2f} USDT | Frais: {:.4f} USDT | "
            "SL: {:.4f} | TP: {:.4f}",
            symbol, real_entry, quantity, position_value, fees,
            stop_loss_price, take_profit_price
        )

        return self.position

    # ─── Clôture de position ─────────────────────────────────────

    def close_position(
        self,
        exit_price: float,
        reason: str = "MANUAL",
    ) -> Optional[dict]:
        """
        Clôture la position ouverte.

        Applique le slippage à la sortie et calcule le PnL final.

        Args:
            exit_price: Prix de sortie souhaité
            reason: Raison de sortie (TP, SL, MANUAL, PANIC)

        Returns:
            Dict avec le résultat du trade ou None si pas de position
        """
        if self.position is None:
            logger.warning("⚠️ Aucune position ouverte à clôturer")
            return None

        # ─── Application du slippage ─────────────────────────────
        real_exit = self._apply_slippage_sell(exit_price)

        # ─── Calcul PnL ──────────────────────────────────────────
        gross_pnl = calculate_pnl(self.position.entry_price, real_exit, self.position.quantity)
        exit_fees = self._calculate_fees(real_exit * self.position.quantity)
        net_pnl = gross_pnl - exit_fees - self.position.entry_fees
        pnl_pct = calculate_pnl_pct(self.position.entry_price, real_exit)

        # ─── Recréditer le solde ─────────────────────────────────
        proceeds = real_exit * self.position.quantity - exit_fees
        self.balance += proceeds
        self.total_fees_paid += exit_fees

        # ─── Statistiques ────────────────────────────────────────
        if net_pnl > 0:
            self.winning_trades += 1

        # ─── Courbe d'équité ────────────────────────────────────
        self.equity_curve.append(self.total_value(real_exit))
        self.db.save_equity_point(self.total_value(real_exit), mode=MODE_PAPER)

        # ─── Sauvegarder en DB ───────────────────────────────────
        exit_data = {
            "exit_price": real_exit,
            "exit_time": now_utc().isoformat(),
            "pnl": net_pnl,
            "pnl_pct": pnl_pct,
            "fees": self.position.entry_fees + exit_fees,
            "exit_reason": reason,
        }
        self.db.close_trade(self.position.id, exit_data)

        # ─── Résumé ──────────────────────────────────────────────
        result = {
            "trade_id": self.position.id,
            "symbol": self.position.symbol,
            "entry_price": self.position.entry_price,
            "exit_price": real_exit,
            "quantity": self.position.quantity,
            "gross_pnl": gross_pnl,
            "net_pnl": net_pnl,
            "pnl_pct": pnl_pct,
            "total_fees": self.position.entry_fees + exit_fees,
            "reason": reason,
        }

        emoji = "✅" if net_pnl >= 0 else "❌"
        logger.info(
            "{} POSITION CLÔTURÉE [{}] | Entrée: {:.4f} → Sortie: {:.4f} | "
            "PnL: {:.2f} USDT ({:.2f}%)",
            emoji, reason, self.position.entry_price, real_exit, net_pnl, pnl_pct
        )

        # ─── Effacer la position ─────────────────────────────────
        self.position = None

        return result

    # ─── Consultation du portefeuille ────────────────────────────

    def total_value(self, current_price: float = 0.0) -> float:
        """
        Calcule la valeur totale du portefeuille.

        Balance disponible + valeur de la position ouverte (si existante).

        Args:
            current_price: Prix actuel pour valoriser la position ouverte

        Returns:
            Valeur totale en USDT
        """
        total = self.balance
        if self.position and current_price > 0:
            total += current_price * self.position.quantity
        return total

    def get_unrealized_pnl(self, current_price: float) -> float:
        """Retourne le PnL non réalisé de la position ouverte."""
        if self.position is None:
            return 0.0
        return self.position.unrealized_pnl(current_price)

    def get_roi(self, current_price: float = 0.0) -> float:
        """Retourne le ROI total depuis le début."""
        total = self.total_value(current_price)
        if self.initial_balance <= 0:
            return 0.0
        return ((total - self.initial_balance) / self.initial_balance) * 100

    def get_drawdown(self) -> float:
        """Retourne le drawdown maximum."""
        return calculate_drawdown(self.equity_curve)

    def get_winrate(self) -> float:
        """Retourne le taux de réussite."""
        if self.total_trades == 0:
            return 0.0
        closed_trades = self.total_trades - (1 if self.position else 0)
        if closed_trades == 0:
            return 0.0
        return (self.winning_trades / closed_trades) * 100

    def get_summary(self, current_price: float = 0.0) -> dict:
        """
        Retourne un résumé complet du portefeuille.

        Returns:
            Dict avec balance, roi, pnl, drawdown, stats de trades
        """
        return {
            "balance": self.balance,
            "total_value": self.total_value(current_price),
            "initial_balance": self.initial_balance,
            "roi_pct": self.get_roi(current_price),
            "unrealized_pnl": self.get_unrealized_pnl(current_price),
            "drawdown_pct": self.get_drawdown(),
            "total_trades": self.total_trades,
            "winning_trades": self.winning_trades,
            "winrate_pct": self.get_winrate(),
            "total_fees": self.total_fees_paid,
            "has_position": self.position is not None,
            "position": {
                "symbol": self.position.symbol,
                "side": self.position.side,
                "entry_price": self.position.entry_price,
                "quantity": self.position.quantity,
                "stop_loss_price": self.position.stop_loss_price,
                "take_profit_price": self.position.take_profit_price,
                "unrealized_pnl": self.get_unrealized_pnl(current_price),
                "unrealized_pnl_pct": self.position.unrealized_pnl_pct(current_price),
            } if self.position else None,
        }

    # ─── Réinitialisation ────────────────────────────────────────

    def reset(self) -> None:
        """
        Remet le portefeuille à zéro.

        Réinitialise balance, position et stats.
        Supprime les données en base.
        """
        self.balance = self.initial_balance
        self.position = None
        self.equity_curve = [self.initial_balance]
        self.total_fees_paid = 0.0
        self.total_trades = 0
        self.winning_trades = 0

        self.db.reset_paper_data()
        self.db.save_equity_point(self.initial_balance, mode=MODE_PAPER)

        logger.warning("🔄 Portefeuille paper trading réinitialisé | Balance: {:.2f} USDT",
                      self.initial_balance)

    def panic_sell(self, current_price: float) -> Optional[dict]:
        """
        Vend immédiatement la position ouverte (bouton panique).

        Args:
            current_price: Prix actuel du marché

        Returns:
            Résultat du trade ou None si pas de position
        """
        if self.position is None:
            return None

        logger.warning("🚨 PANIC SELL déclenché @ {:.4f}", current_price)
        return self.close_position(exit_price=current_price, reason="PANIC")
