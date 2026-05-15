"""
Moteur principal du bot de trading.
Orchestre tous les composants : données, signaux, risque, exécution.

Architecture : Event-driven on candle close
Le bot NE fonctionne PAS en boucle tick-à-tick mais réagit
uniquement à la clôture de chaque bougie 15m.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime
from enum import Enum
from typing import Optional

from loguru import logger

from app.core.config import Settings
from app.core.constants import MODE_PAPER, MODE_REAL, SIGNAL_LONG, SIGNAL_NONE
from app.core.utils import now_utc, timeframe_to_seconds
from app.data.database import Database
from app.data.indicators import Indicators
from app.data.market_data import MarketData
from app.trading.decision_logger import DecisionLogger
from app.trading.paper_wallet import PaperWallet
from app.trading.real_exchange import RealExchange
from app.trading.risk_management import RiskManager
from app.trading.signals import Signal, SignalGenerator
from app.trading.trailing_stop import TrailingStopManager, TrailingStopState


class BotState(str, Enum):
    """États possibles du bot."""
    STOPPED = "STOPPED"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    ERROR = "ERROR"
    WAITING = "WAITING"   # Attente prochaine clôture de bougie


class TradingBot:
    """
    Bot de trading algorithmique SUI/USDT.

    Architecture event-driven :
    Le bot s'exécute dans un thread séparé et ne prend des décisions
    QU'APRÈS la clôture complète d'une bougie 15m.

    Flux d'exécution :
    1. Récupérer les bougies OHLCV
    2. Calculer les indicateurs
    3. Vérifier si la dernière bougie est clôturée
    4. Si oui : évaluer le signal
    5. Si signal LONG : vérifier les règles de risque
    6. Si autorisé : ouvrir la position
    7. Surveiller la position (SL/TP) en temps réel
    8. Attendre la prochaine clôture de bougie

    Exemple:
        bot = TradingBot(settings, db)
        bot.start()
        # ... plus tard
        bot.stop()
    """

    def __init__(self, settings: Settings, db: Database) -> None:
        self.settings = settings
        self.db = db

        # ─── Composants ──────────────────────────────────────────
        self.market_data = MarketData(settings)
        self.indicators = Indicators()
        self.decision_logger = DecisionLogger(log_path="logs/decisions.jsonl")
        self.signal_gen = SignalGenerator(settings, decision_logger=self.decision_logger)
        self.risk_manager = RiskManager(settings, db)
        self.trailing_stop_mgr = TrailingStopManager(atr_multiplier=1.5, use_breakeven=True)

        # ─── Portefeuille (selon le mode) ────────────────────────
        self.paper_wallet: Optional[PaperWallet] = None
        self.real_exchange: Optional[RealExchange] = None

        if settings.is_paper_mode:
            self.paper_wallet = PaperWallet(settings, db)
        else:
            self.real_exchange = RealExchange(settings)

        # ─── État ────────────────────────────────────────────────
        self._state: BotState = BotState.STOPPED
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._trailing_state: Optional[TrailingStopState] = None

        # ─── Métriques temps réel ────────────────────────────────
        self.last_signal: Optional[Signal] = None
        self.last_price: float = 0.0
        self.last_update: Optional[datetime] = None
        self.last_candle_ts: int = 0
        self.loop_count: int = 0
        self.errors_count: int = 0

        logger.info(
            "🤖 TradingBot initialisé | Mode: {} | Symbol: {} | Timeframe: {}",
            settings.trading_mode.value,
            settings.symbol,
            settings.timeframe,
        )


    # ─── Contrôle du bot ─────────────────────────────────────────

    def start(self) -> None:
        """
        Démarre le bot dans un thread séparé.

        Le bot tourne en arrière-plan et prend des décisions
        uniquement à la clôture de chaque bougie.
        """
        if self._state == BotState.RUNNING:
            logger.warning("⚠️ Bot déjà en cours d'exécution")
            return

        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop,
            name="TradingBotThread",
            daemon=True,
        )
        self._thread.start()
        self._state = BotState.RUNNING

        logger.info("🚀 Bot démarré | Mode: {}", self.settings.trading_mode.value)

    def stop(self) -> None:
        """Arrête proprement le bot."""
        if self._state == BotState.STOPPED:
            return

        logger.info("⏹️ Arrêt du bot...")
        self._stop_event.set()
        self._state = BotState.STOPPED

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=10)

        logger.info("✅ Bot arrêté")

    def pause(self) -> None:
        """Pause le bot (sans fermer les positions)."""
        self._state = BotState.PAUSED
        logger.info("⏸️ Bot mis en pause")

    def resume(self) -> None:
        """Reprend le bot après une pause."""
        if self._state == BotState.PAUSED:
            self._state = BotState.RUNNING
            logger.info("▶️ Bot repris")

    def panic_sell(self) -> Optional[dict]:
        """
        Vend immédiatement toute position ouverte (bouton panique).

        Returns:
            Résultat de la vente ou None
        """
        logger.warning("🚨 PANIC SELL déclenché par l'utilisateur !")

        if self.paper_wallet:
            result = self.paper_wallet.panic_sell(self.last_price)
            if result:
                logger.warning(
                    "🚨 Position liquidée en urgence | PnL: {:.2f} USDT",
                    result.get("net_pnl", 0)
                )
            return result

        if self.real_exchange:
            # En mode réel, vendre immédiatement
            open_trade = self.db.get_open_trade(mode=MODE_REAL)
            if open_trade:
                try:
                    self.real_exchange.place_market_sell(
                        self.settings.symbol,
                        open_trade["quantity"],
                    )
                except Exception as e:
                    logger.error("❌ Erreur panic sell réel: {}", str(e))

        return None

    # ─── Boucle principale ────────────────────────────────────────

    def _run_loop(self) -> None:
        """
        Boucle principale du bot.

        Fonctionne en mode EVENT-DRIVEN sur clôture de bougie.
        NE fait PAS de décisions sur des bougies en cours de formation.

        Interval : vérifie toutes les 30 secondes si une bougie a clôturé.
        """
        logger.info("⚙️ Boucle de trading démarrée")
        candle_seconds = timeframe_to_seconds(self.settings.timeframe)
        check_interval = min(30, candle_seconds // 4)  # Vérification ~4x par bougie

        while not self._stop_event.is_set():
            if self._state == BotState.PAUSED:
                time.sleep(5)
                continue

            try:
                self._tick()
                self.loop_count += 1
                self.last_update = now_utc()

            except Exception as e:
                self.errors_count += 1
                logger.error("❌ Erreur dans la boucle: {} | Total erreurs: {}", str(e), self.errors_count)

                # Suspension après trop d'erreurs consécutives
                if self.errors_count >= 10:
                    self._state = BotState.ERROR
                    logger.critical("💀 Trop d'erreurs ({}), bot suspendu", self.errors_count)
                    break

                time.sleep(30)  # Attendre avant de réessayer

            # Attendre avant le prochain cycle
            self._stop_event.wait(check_interval)

        logger.info("⏹️ Boucle de trading terminée")

    def _tick(self) -> None:
        """
        Un cycle complet du bot.

        Ordre d'exécution :
        1. Récupérer le prix actuel
        2. Surveiller la position ouverte (SL/TP)
        3. Récupérer les bougies OHLCV
        4. Calculer les indicateurs
        5. Évaluer le signal (sur bougie clôturée uniquement)
        6. Agir sur le signal si les conditions de risque sont remplies
        """
        symbol = self.settings.symbol

        # ─── 1. Prix actuel ─────────────────────────────────────────
        try:
            self.last_price = self.market_data.get_current_price(symbol)
        except Exception as e:
            logger.warning("⚠️ Impossible de récupérer le prix: {}", str(e))
            return

        # ─── 2. Surveillance position (SL/TP) ─────────────────────
        if self._has_open_position():
            self._monitor_position()
            # Si une position est ouverte, on surveille mais on n'ouvre pas
            return

        # ─── 3. Récupérer les bougies ─────────────────────────────
        try:
            df = self.market_data.get_ohlcv(symbol, self.settings.timeframe, limit=200)
        except Exception as e:
            logger.warning("⚠️ Erreur récupération OHLCV: {}", str(e))
            return

        if df.empty or len(df) < self.settings.ema_period + 10:
            logger.debug("⏳ Données insuffisantes ({} bougies)", len(df))
            return

        # ─── 4. Calculer les indicateurs ──────────────────────────
        df = self.indicators.add_all(df, ema_period=self.settings.ema_period)

        # ─── 5. Évaluer le signal ─────────────────────────────────
        signal = self.signal_gen.evaluate(df)
        self.last_signal = signal

        if signal.type == SIGNAL_NONE:
            logger.debug("📊 Pas de signal | Raisons: {}", " | ".join(signal.reasons[:2]))
            return

        # ─── 6. Signal détecté ! Vérifier les règles de risque ───
        logger.info("🎯 Signal {} détecté | Confiance: {:.0f}%", signal.type, signal.confidence)

        if signal.type == SIGNAL_LONG:
            self._handle_long_signal(signal)

    def _handle_long_signal(self, signal: Signal) -> None:
        """Traite un signal LONG : vérification risque + ouverture position."""
        balance = self._get_available_balance()

        # ─── Vérification des règles de risque ──────────────────
        can_trade, reason = self.risk_manager.can_trade(
            balance=balance,
            current_price=self.last_price,
            mode=self.settings.trading_mode.value,
        )

        if not can_trade:
            logger.info("🚫 Trade bloqué par le gestionnaire de risque: {}", reason)
            return

        # ─── Calcul de la taille de position ──────────────────
        quantity = self.risk_manager.calculate_position_size(
            balance=balance,
            entry_price=self.last_price,
        )

        if quantity <= 0:
            logger.warning("⚠️ Quantité calculée = 0, trade annulé")
            return

        # ─── Ouverture de position ────────────────────────────
        if self.settings.is_paper_mode and self.paper_wallet:
            position = self.paper_wallet.open_position(
                symbol=self.settings.symbol,
                side="LONG",
                entry_price=self.last_price,
                quantity=quantity,
                stop_loss_price=signal.stop_loss_price,
                take_profit_price=signal.take_profit_price,
            )

            if position:
                self.risk_manager.record_trade_executed()
                # Initialiser le trailing stop pour cette position
                self._trailing_state = self.trailing_stop_mgr.init_state(
                    entry_price=position.entry_price,
                    initial_sl=signal.stop_loss_price,
                )
                logger.info(
                    "✅ Position paper ouverte | {} @ {:.4f} | Qté: {:.4f}",
                    self.settings.symbol, position.entry_price, position.quantity
                )

        elif self.settings.is_real_mode and self.real_exchange:
            # ⚠️ MODE RÉEL
            try:
                order = self.real_exchange.place_market_buy(self.settings.symbol, quantity)
                real_price = float(order.get("average", self.last_price))

                # Sauvegarder le trade en DB
                self.db.save_trade({
                    "mode": MODE_REAL,
                    "symbol": self.settings.symbol,
                    "side": "LONG",
                    "entry_price": real_price,
                    "quantity": quantity,
                    "entry_time": now_utc().isoformat(),
                    "status": "OPEN",
                    "timeframe": self.settings.timeframe,
                    "extra_data": {
                        "stop_loss_price": signal.stop_loss_price,
                        "take_profit_price": signal.take_profit_price,
                        "order_id": order.get("id"),
                    },
                })

                self.risk_manager.record_trade_executed()

                # Tenter de placer un SL sur l'exchange
                self.real_exchange.place_stop_loss(
                    self.settings.symbol, quantity, signal.stop_loss_price
                )

            except Exception as e:
                logger.error("❌ Erreur ouverture position réelle: {}", str(e))

    def _monitor_position(self) -> None:
        """Surveille la position ouverte, gère le trailing stop et déclenche SL/TP."""
        open_trade = self.db.get_open_trade(mode=self.settings.trading_mode.value)
        if not open_trade:
            self._trailing_state = None
            return

        import json
        extra = {}
        try:
            extra = json.loads(open_trade.get("extra_data", "{}") or "{}")
        except Exception:
            pass

        position_dict = {
            "entry_price": open_trade["entry_price"],
            "stop_loss_price": extra.get("stop_loss_price", 0),
            "take_profit_price": extra.get("take_profit_price", 0),
            "trailing_stop_price": extra.get("trailing_stop_price", 0),
        }

        exit_reason = self.signal_gen.check_exit_conditions(
            position=position_dict,
            current_price=self.last_price,
        )

        if exit_reason:
            if self.settings.is_paper_mode and self.paper_wallet:
                self.paper_wallet.close_position(
                    exit_price=self.last_price,
                    reason=exit_reason,
                )
            elif self.settings.is_real_mode and self.real_exchange:
                try:
                    self.real_exchange.place_market_sell(
                        self.settings.symbol,
                        open_trade["quantity"],
                    )
                    self.db.close_trade(open_trade["id"], {
                        "exit_price": self.last_price,
                        "exit_time": now_utc().isoformat(),
                        "exit_reason": exit_reason,
                        "pnl": 0,  # Sera calculé depuis l'ordre réel
                        "pnl_pct": 0,
                        "fees": 0,
                    })
                except Exception as e:
                    logger.error("❌ Erreur clôture réelle: {}", str(e))

    # ─── Helpers ─────────────────────────────────────────────────

    def _has_open_position(self) -> bool:
        """Vérifie si une position est ouverte."""
        if self.paper_wallet:
            return self.paper_wallet.position is not None
        return self.db.get_open_trade(mode=MODE_REAL) is not None

    def _get_available_balance(self) -> float:
        """Retourne le solde disponible."""
        if self.paper_wallet:
            return self.paper_wallet.balance
        if self.real_exchange:
            try:
                balance = self.real_exchange.get_balance()
                return float(balance.get("USDT", 0))
            except Exception:
                return 0.0
        return 0.0

    # ─── Propriétés d'état ────────────────────────────────────────

    @property
    def state(self) -> BotState:
        """État actuel du bot."""
        return self._state

    @property
    def is_running(self) -> bool:
        """True si le bot est actif."""
        return self._state == BotState.RUNNING

    def get_status(self) -> dict:
        """
        Retourne un snapshot complet de l'état du bot.

        Returns:
            Dict avec état, prix, signal, métriques
        """
        portfolio = {}
        if self.paper_wallet:
            portfolio = self.paper_wallet.get_summary(self.last_price)

        return {
            "state": self._state.value,
            "mode": self.settings.trading_mode.value,
            "symbol": self.settings.symbol,
            "timeframe": self.settings.timeframe,
            "last_price": self.last_price,
            "last_update": self.last_update.isoformat() if self.last_update else None,
            "last_signal": {
                "type": self.last_signal.type,
                "confidence": self.last_signal.confidence,
                "reasons": self.last_signal.reasons,
            } if self.last_signal else None,
            "loop_count": self.loop_count,
            "errors_count": self.errors_count,
            "risk_suspended": self.risk_manager.is_suspended,
            "portfolio": portfolio,
        }
