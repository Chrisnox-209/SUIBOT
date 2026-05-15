"""
Système de logging centralisé avec Loguru.
Fournit un logger structuré avec rotation, niveaux personnalisés et sink mémoire.
"""

from __future__ import annotations

import sys
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Deque

from loguru import logger

from app.core.constants import LOG_PATH, MAX_LOG_LINES

# ─── Buffer mémoire pour l'interface Streamlit ───────────────────
_log_buffer: Deque[dict] = deque(maxlen=MAX_LOG_LINES)


def _memory_sink(message) -> None:
    """Sink Loguru qui stocke les messages en mémoire pour l'UI."""
    record = message.record
    _log_buffer.append(
        {
            "timestamp": record["time"].strftime("%H:%M:%S"),
            "level": record["level"].name,
            "message": record["message"],
            "module": record["name"],
        }
    )


def setup_logger(log_level: str = "INFO", log_file: str | Path = LOG_PATH) -> None:
    """
    Configure le logger global.

    Args:
        log_level: Niveau de log (DEBUG, INFO, WARNING, ERROR)
        log_file: Chemin du fichier de log
    """
    # Supprimer la config par défaut
    logger.remove()

    # ─── Console (coloré) ────────────────────────────────────────
    logger.add(
        sys.stderr,
        level=log_level,
        format=(
            "<green>{time:HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        ),
        colorize=True,
        backtrace=True,
        diagnose=True,
    )

    # ─── Fichier (rotation quotidienne) ──────────────────────────
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logger.add(
        str(log_path),
        level=log_level,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{line} | {message}",
        rotation="00:00",        # Rotation à minuit
        retention="7 days",      # Garder 7 jours
        compression="zip",       # Compresser les anciens logs
        encoding="utf-8",
        backtrace=True,
        diagnose=False,          # Pas de données sensibles dans les logs fichier
    )

    # ─── Buffer mémoire (pour Streamlit) ─────────────────────────
    logger.add(
        _memory_sink,
        level="DEBUG",
        format="{message}",
    )

    logger.info("🤖 SUIBot Logger initialisé | Niveau: {} | Fichier: {}", log_level, log_path)


def get_log_buffer() -> list[dict]:
    """
    Retourne les derniers messages de log pour l'interface.

    Returns:
        Liste de dicts avec timestamp, level, message, module
    """
    return list(_log_buffer)


def clear_log_buffer() -> None:
    """Vide le buffer de logs en mémoire."""
    _log_buffer.clear()


def get_logger(name: str):
    """
    Retourne un logger avec contexte de module.

    Args:
        name: Nom du module (utilisé dans les logs)

    Returns:
        Logger Loguru contextualisé
    """
    return logger.bind(name=name)
