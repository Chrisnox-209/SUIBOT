"""
Journal de decisions de trading.

Pour chaque bougie analysee, enregistre un log structure complet :
- Regime de marche
- Resultat de chaque condition (PASS/FAIL)
- Decision finale (SIGNAL / REJECTED) et raison
- Score de confiance

Stockage : fichier JSONL (une decision par ligne) + SQLite optionnel.
Visible dans le dashboard Streamlit.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from loguru import logger


class DecisionLogger:
    """
    Journal structuree de chaque decision du bot.

    Chaque entree est un dict serialise en JSON sur une seule ligne (JSONL).
    Le fichier peut etre lu depuis le dashboard pour afficher l'historique
    des decisions avec PASS/FAIL par condition.

    Exemple de sortie :
        [2026-05-09 15:00] SUI/USDT 15m
        Regime: TREND_UP (conf: 81%)
        EMA50 Trend   : PASS  Close 1.523 > EMA 1.498
        Pullback      : PASS  Low proche EMA (ecart 0.3%)
        Volume        : FAIL  ratio 1.2x < 1.5x requis
        ATR Filter    : PASS  ATR 1.8% < 3%
        Score         : 75/100
        => SIGNAL REJECTED | Reason: insufficient volume

    Exemple d'utilisation:
        dl = DecisionLogger("logs/decisions.jsonl")
        dl.log(symbol="SUI/USDT", regime=..., conditions=..., signal="REJECTED", ...)
    """

    def __init__(self, log_path: str = "logs/decisions.jsonl") -> None:
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._buffer: list[dict] = []   # Buffer en memoire pour le dashboard
        self._max_buffer = 200          # Limite du buffer

    def log(
        self,
        symbol: str,
        timeframe: str,
        candle_timestamp: Optional[int],
        regime: dict,
        conditions: list[dict],
        score: float,
        max_score: float,
        signal_type: str,
        decision: str,
        reason: str,
        extra: Optional[dict] = None,
    ) -> dict:
        """
        Enregistre une decision complete dans le journal.

        Args:
            symbol: Paire tradee (ex: SUI/USDT)
            timeframe: Timeframe (ex: 15m)
            candle_timestamp: Timestamp de la bougie analysee (ms)
            regime: Dict du RegimeResult.to_dict()
            conditions: Liste de dicts {name, result, detail}
            score: Score total obtenu
            max_score: Score maximum possible
            signal_type: Type de signal (LONG, NONE, ...)
            decision: SIGNAL ou REJECTED
            reason: Raison courte de la decision
            extra: Donnees supplementaires (prix entree, SL, TP, ...)

        Returns:
            Le dict de l'entree loggee
        """
        now = datetime.utcnow()
        entry = {
            "ts": now.isoformat(),
            "ts_display": now.strftime("%Y-%m-%d %H:%M"),
            "symbol": symbol,
            "timeframe": timeframe,
            "candle_ts": candle_timestamp,
            "regime": regime,
            "conditions": conditions,
            "score": round(score, 1),
            "max_score": max_score,
            "confidence_pct": round((score / max_score * 100) if max_score > 0 else 0, 1),
            "signal_type": signal_type,
            "decision": decision,
            "reason": reason,
            "extra": extra or {},
        }

        # Ecriture JSONL
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except IOError as e:
            logger.warning("Impossible d'ecrire dans le journal: {}", str(e))

        # Buffer memoire pour l'UI
        self._buffer.append(entry)
        if len(self._buffer) > self._max_buffer:
            self._buffer = self._buffer[-self._max_buffer:]

        # Log lisible dans la console
        self._print_readable(entry)

        return entry

    def _print_readable(self, entry: dict) -> None:
        """Affiche une version lisible dans les logs Loguru."""
        lines = [
            f"[{entry['ts_display']}] {entry['symbol']} {entry['timeframe']}",
            f"  Regime   : {entry['regime'].get('regime', 'N/A')} "
            f"(conf: {entry['regime'].get('confidence', 0)*100:.0f}%)",
        ]
        for cond in entry.get("conditions", []):
            icon = "PASS" if cond.get("result") else "FAIL"
            lines.append(f"  {cond.get('name', '?'):<14}: {icon}  {cond.get('detail', '')}")
        lines.append(
            f"  Score    : {entry['score']}/{entry['max_score']} "
            f"({entry['confidence_pct']:.0f}%)"
        )
        lines.append(f"  => {entry['decision']} | {entry['reason']}")

        if entry["decision"] == "SIGNAL":
            logger.info("\n".join(lines))
        else:
            logger.debug("\n".join(lines))

    def get_recent(self, limit: int = 50) -> list[dict]:
        """Retourne les N dernieres decisions du buffer memoire."""
        return list(reversed(self._buffer[-limit:]))

    def load_from_file(self, limit: int = 100) -> list[dict]:
        """Charge les dernieres decisions depuis le fichier JSONL."""
        if not self.log_path.exists():
            return []
        entries = []
        try:
            with open(self.log_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            for line in reversed(lines[-limit:]):
                line = line.strip()
                if line:
                    try:
                        entries.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
        except IOError:
            return []
        return entries

    def clear(self) -> None:
        """Vide le fichier journal et le buffer."""
        self._buffer.clear()
        if self.log_path.exists():
            self.log_path.write_text("", encoding="utf-8")
        logger.info("Journal de decisions efface")
