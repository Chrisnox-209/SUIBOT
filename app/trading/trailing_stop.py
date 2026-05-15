"""
Trailing Stop Loss intelligent.

Fonctionnalités :
1. Break-even automatique : si le trade atteint +1R -> SL deplace a entry
2. Trailing base sur ATR : SL suit le prix avec buffer = ATR * multiplier
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from loguru import logger


@dataclass
class TrailingStopState:
    """Etat courant du trailing stop pour une position ouverte."""
    entry_price: float
    initial_sl: float
    current_sl: float
    is_at_breakeven: bool = False
    highest_price_seen: float = 0.0
    trail_updates: int = 0
    history: list[dict] = field(default_factory=list)

    @property
    def risk_distance(self) -> float:
        """Distance 1R = entry - initial_sl."""
        return abs(self.entry_price - self.initial_sl)


class TrailingStopManager:
    """
    Gestionnaire de trailing stop dynamique.

    Modes :
    - Break-even : deplace le SL au prix d'entree quand +1R est atteint
    - ATR Trailing : le SL suit le prix avec un buffer = ATR * multiplicateur

    Exemple:
        ts = TrailingStopManager(atr_multiplier=1.5, use_breakeven=True)
        state = ts.init_state(entry=1.50, initial_sl=1.475)
        new_sl, event = ts.update(state, current_price=1.55, atr=0.02)
    """

    def __init__(
        self,
        atr_multiplier: float = 1.5,
        use_breakeven: bool = True,
        breakeven_trigger_r: float = 1.0,
    ) -> None:
        self.atr_multiplier = atr_multiplier
        self.use_breakeven = use_breakeven
        self.breakeven_trigger_r = breakeven_trigger_r

    def init_state(self, entry_price: float, initial_sl: float) -> TrailingStopState:
        """Initialise l'etat du trailing stop a l'ouverture de position."""
        state = TrailingStopState(
            entry_price=entry_price,
            initial_sl=initial_sl,
            current_sl=initial_sl,
            highest_price_seen=entry_price,
        )
        logger.debug(
            "Trailing init | Entry: {:.4f} | SL: {:.4f} | 1R: {:.4f}",
            entry_price, initial_sl, state.risk_distance
        )
        return state

    def update(
        self,
        state: TrailingStopState,
        current_price: float,
        atr: float,
    ) -> tuple[float, Optional[str]]:
        """
        Met a jour le trailing stop.

        Ordre d'execution :
        1. Break-even si prix >= entry + 1R
        2. ATR Trailing si nouveau plus haut
        3. Ne jamais baisser le SL

        Returns:
            (nouveau_sl, evenement_str_ou_None)
        """
        event = None
        new_sl = state.current_sl

        if current_price > state.highest_price_seen:
            state.highest_price_seen = current_price

        # Break-even
        if (
            self.use_breakeven
            and not state.is_at_breakeven
            and current_price >= state.entry_price + (state.risk_distance * self.breakeven_trigger_r)
        ):
            new_sl = max(new_sl, state.entry_price)
            state.is_at_breakeven = True
            event = f"BREAKEVEN | SL -> {new_sl:.4f}"
            logger.info("Break-even active | Nouveau SL: {:.4f}", new_sl)

        # ATR Trailing
        if atr > 0:
            atr_trail_sl = state.highest_price_seen - (atr * self.atr_multiplier)
            if atr_trail_sl > new_sl:
                new_sl = atr_trail_sl
                if event is None:
                    event = f"TRAIL | SL -> {new_sl:.4f}"

        # Appliquer seulement si le SL monte
        if new_sl > state.current_sl:
            state.current_sl = new_sl
            state.trail_updates += 1
            state.history.append({"price": current_price, "new_sl": new_sl, "event": event})

        return state.current_sl, event

    def is_stopped_out(self, state: TrailingStopState, current_price: float) -> bool:
        """Retourne True si le prix a touche le trailing stop."""
        return current_price <= state.current_sl

    def get_summary(self, state: TrailingStopState, current_price: float) -> dict:
        """Resume de l'etat du trailing stop."""
        unrealized_r = 0.0
        if state.risk_distance > 0:
            unrealized_r = (current_price - state.entry_price) / state.risk_distance
        return {
            "current_sl": state.current_sl,
            "initial_sl": state.initial_sl,
            "is_at_breakeven": state.is_at_breakeven,
            "highest_price": state.highest_price_seen,
            "trail_updates": state.trail_updates,
            "unrealized_r": round(unrealized_r, 2),
            "buffer_pct": round(
                ((current_price - state.current_sl) / current_price) * 100, 3
            ) if current_price > 0 else 0.0,
        }
