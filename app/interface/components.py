"""
Composants UI réutilisables pour le dashboard Streamlit.
Métriques, cartes, badges et éléments visuels personnalisés.
"""

from __future__ import annotations

import streamlit as st

from app.core.constants import COLOR_DANGER, COLOR_SUCCESS, COLOR_WARNING
from app.core.utils import format_pct, format_usdt


def metric_card(
    label: str,
    value: str,
    delta: str | None = None,
    delta_positive: bool | None = None,
    help_text: str | None = None,
    icon: str = "",
) -> None:
    """
    Affiche une carte de métrique stylisée.

    Args:
        label: Titre de la métrique
        value: Valeur principale à afficher
        delta: Variation (optionnel)
        delta_positive: True = vert, False = rouge, None = neutre
        help_text: Texte d'aide au survol
        icon: Emoji ou icône
    """
    delta_color = ""
    if delta and delta_positive is not None:
        delta_color = COLOR_SUCCESS if delta_positive else COLOR_DANGER

    delta_html = ""
    if delta:
        delta_html = f'<p style="color:{delta_color}; font-size:0.85rem; margin:0;">{delta}</p>'

    help_attr = f'title="{help_text}"' if help_text else ""

    st.markdown(
        f"""
        <div class="metric-card" {help_attr}>
            <p class="metric-label">{icon} {label}</p>
            <p class="metric-value">{value}</p>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_badge(status: str) -> str:
    """
    Génère un badge HTML coloré pour un statut.

    Args:
        status: Statut du bot (RUNNING, STOPPED, PAUSED, ERROR)

    Returns:
        HTML du badge
    """
    colors = {
        "RUNNING": ("#00C896", "#002a1f"),
        "STOPPED": ("#94A3B8", "#1a1f2e"),
        "PAUSED": ("#FEB019", "#2a1f00"),
        "ERROR": ("#FF4560", "#2a0010"),
        "WAITING": ("#00D4FF", "#001a2a"),
        "PAPER": ("#7B61FF", "#1a0e2a"),
        "REAL": ("#FF4560", "#2a0010"),
    }

    fg, bg = colors.get(status, ("#94A3B8", "#1a1f2e"))
    return (
        f'<span style="'
        f"background:{bg}; color:{fg}; "
        f"padding:3px 10px; border-radius:20px; "
        f"font-size:0.8rem; font-weight:600; "
        f'border:1px solid {fg}33;">'
        f"{status}</span>"
    )


def pnl_badge(pnl: float, show_usdt: bool = True) -> str:
    """
    Génère un badge coloré pour le PnL.

    Args:
        pnl: Valeur du PnL en USDT
        show_usdt: Afficher l'unité USDT

    Returns:
        HTML du badge PnL
    """
    color = COLOR_SUCCESS if pnl >= 0 else COLOR_DANGER
    bg = "rgba(0,200,150,0.1)" if pnl >= 0 else "rgba(255,69,96,0.1)"
    sign = "+" if pnl > 0 else ""
    value = f"{sign}{pnl:.2f}" + (" USDT" if show_usdt else "%")

    return (
        f'<span style="'
        f"color:{color}; background:{bg}; "
        f"padding:3px 8px; border-radius:4px; "
        f'font-weight:600; font-size:0.9rem;">'
        f"{value}</span>"
    )


def signal_card(signal_type: str, confidence: float, reasons: list[str]) -> None:
    """
    Affiche la carte du dernier signal analysé.

    Args:
        signal_type: Type de signal (LONG, SHORT, NONE)
        confidence: Score de confiance 0-100
        reasons: Liste des raisons du signal
    """
    if signal_type == "LONG":
        color = COLOR_SUCCESS
        bg = "rgba(0,200,150,0.1)"
        emoji = "🟢"
    elif signal_type == "SHORT":
        color = COLOR_DANGER
        bg = "rgba(255,69,96,0.1)"
        emoji = "🔴"
    else:
        color = "#94A3B8"
        bg = "rgba(148,163,184,0.1)"
        emoji = "⚪"

    st.markdown(
        f"""
        <div style="
            background:{bg};
            border:1px solid {color}33;
            border-left:4px solid {color};
            border-radius:8px;
            padding:12px 16px;
            margin:8px 0;
        ">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                <span style="color:{color}; font-weight:700; font-size:1.1rem;">
                    {emoji} Signal : {signal_type}
                </span>
                <span style="color:{color}; font-size:0.85rem; font-weight:600;">
                    Confiance : {confidence:.0f}%
                </span>
            </div>
            <div style="margin-top:6px;">
                {"".join(f'<p style="color:#94A3B8; font-size:0.8rem; margin:2px 0;">{r}</p>' for r in reasons[:4])}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def position_card(position: dict, current_price: float) -> None:
    """
    Affiche les informations de la position ouverte.

    Args:
        position: Dict de la position (entry_price, sl, tp, qty, etc.)
        current_price: Prix actuel pour le PnL live
    """
    if not position:
        st.markdown(
            """
            <div class="metric-card" style="text-align:center; color:#94A3B8;">
                <p style="font-size:1.5rem; margin:0;">💤</p>
                <p style="margin:4px 0; font-weight:600;">Aucune position ouverte</p>
                <p style="font-size:0.8rem; margin:0;">Le bot attend un signal...</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    entry = position.get("entry_price", 0)
    qty = position.get("quantity", 0)
    sl = position.get("stop_loss_price", 0)
    tp = position.get("take_profit_price", 0)
    pnl = position.get("unrealized_pnl", 0)
    pnl_pct = position.get("unrealized_pnl_pct", 0)

    pnl_color = COLOR_SUCCESS if pnl >= 0 else COLOR_DANGER
    pnl_sign = "+" if pnl > 0 else ""

    st.markdown(
        f"""
        <div class="metric-card" style="border-left:4px solid {pnl_color};">
            <p class="metric-label">📈 Position LONG Active</p>
            <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-top:8px;">
                <div>
                    <p style="color:#94A3B8; font-size:0.75rem; margin:0;">Entrée</p>
                    <p style="color:#E2E8F0; font-weight:600; margin:2px 0;">{entry:.4f} USDT</p>
                </div>
                <div>
                    <p style="color:#94A3B8; font-size:0.75rem; margin:0;">PnL Live</p>
                    <p style="color:{pnl_color}; font-weight:700; margin:2px 0;">
                        {pnl_sign}{pnl:.2f} USDT ({pnl_sign}{pnl_pct:.2f}%)
                    </p>
                </div>
                <div>
                    <p style="color:#94A3B8; font-size:0.75rem; margin:0;">Stop Loss 🛑</p>
                    <p style="color:#FF4560; font-weight:600; margin:2px 0;">{sl:.4f} USDT</p>
                </div>
                <div>
                    <p style="color:#94A3B8; font-size:0.75rem; margin:0;">Take Profit 🎯</p>
                    <p style="color:#00C896; font-weight:600; margin:2px 0;">{tp:.4f} USDT</p>
                </div>
            </div>
            <p style="color:#94A3B8; font-size:0.75rem; margin:8px 0 0 0;">
                Quantité : {qty:.4f} SUI | Valeur : {entry * qty:.2f} USDT
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def risk_calculator_display(risk_summary: dict) -> None:
    """
    Affiche le calculateur de risque de manière pédagogique.

    Args:
        risk_summary: Dict avec tous les paramètres de risque
    """
    st.markdown("#### 📐 Calculateur de Risque")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown(
            f"""
            <div class="metric-card">
                <p class="metric-label">📦 Taille position</p>
                <p class="metric-value">{risk_summary.get('quantity', 0):.4f} SUI</p>
                <p style="color:#94A3B8; font-size:0.8rem;">{format_usdt(risk_summary.get('position_value', 0))}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col2:
        max_loss = risk_summary.get("max_loss_usdt", 0)
        st.markdown(
            f"""
            <div class="metric-card">
                <p class="metric-label">🛑 Perte maximale</p>
                <p class="metric-value" style="color:#FF4560;">{format_usdt(max_loss)}</p>
                <p style="color:#94A3B8; font-size:0.8rem;">Risque {risk_summary.get('risk_pct', 1):.1f}%</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col3:
        max_gain = risk_summary.get("max_gain_usdt", 0)
        st.markdown(
            f"""
            <div class="metric-card">
                <p class="metric-label">🎯 Gain potentiel</p>
                <p class="metric-value" style="color:#00C896;">{format_usdt(max_gain)}</p>
                <p style="color:#94A3B8; font-size:0.8rem;">Ratio R/R {risk_summary.get('rr_ratio', 0):.1f}:1</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    fees = risk_summary.get("fees_estimate", 0)
    st.info(f"💡 Frais estimés (entrée + sortie) : **{fees:.4f} USDT** (0.2% du total)")


def log_entry_html(log: dict) -> str:
    """
    Génère le HTML d'une entrée de log.

    Args:
        log: Dict avec timestamp, level, message

    Returns:
        HTML formaté
    """
    colors = {
        "DEBUG": "#94A3B8",
        "INFO": "#00D4FF",
        "WARNING": "#FEB019",
        "ERROR": "#FF4560",
        "CRITICAL": "#FF0055",
        "SUCCESS": "#00C896",
    }
    color = colors.get(log.get("level", "INFO"), "#94A3B8")

    return (
        f'<div style="'
        f"font-family: 'Fira Code', monospace; "
        f'font-size:0.78rem; padding:2px 0; line-height:1.5;">'
        f'<span style="color:#475569;">[{log.get("timestamp", "?")}]</span> '
        f'<span style="color:{color}; font-weight:600;">[{log.get("level", "INFO"): <8}]</span> '
        f'<span style="color:#CBD5E1;">{log.get("message", "")}</span>'
        f"</div>"
    )


def trades_table(trades: list[dict]) -> None:
    """
    Affiche un tableau de trades stylisé.

    Args:
        trades: Liste des trades clôturés
    """
    import pandas as pd

    if not trades:
        st.markdown(
            """
            <div style="text-align:center; color:#94A3B8; padding:20px;">
                <p style="font-size:2rem; margin:0;">📭</p>
                <p>Aucun trade clôturé pour le moment</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    # Préparer le DataFrame
    df_trades = pd.DataFrame(trades)

    # Colonnes à afficher
    columns_to_show = {
        "entry_time": "Entrée",
        "exit_time": "Sortie",
        "side": "Côté",
        "entry_price": "Prix entrée",
        "exit_price": "Prix sortie",
        "quantity": "Quantité",
        "pnl": "PnL (USDT)",
        "pnl_pct": "PnL (%)",
        "exit_reason": "Raison",
        "fees": "Frais",
    }

    available = [c for c in columns_to_show.keys() if c in df_trades.columns]
    df_display = df_trades[available].copy()

    # Formatage
    if "entry_time" in df_display.columns:
        df_display["entry_time"] = pd.to_datetime(df_display["entry_time"]).dt.strftime("%m/%d %H:%M")
    if "exit_time" in df_display.columns:
        df_display["exit_time"] = pd.to_datetime(df_display["exit_time"]).dt.strftime("%m/%d %H:%M")
    if "entry_price" in df_display.columns:
        df_display["entry_price"] = df_display["entry_price"].apply(lambda x: f"{x:.4f}")
    if "exit_price" in df_display.columns:
        df_display["exit_price"] = df_display["exit_price"].apply(lambda x: f"{x:.4f}" if x else "N/A")
    if "pnl" in df_display.columns:
        df_display["pnl"] = df_display["pnl"].apply(
            lambda x: f"{'+'if(x or 0)>0 else ''}{x:.2f}" if x else "—"
        )
    if "pnl_pct" in df_display.columns:
        df_display["pnl_pct"] = df_display["pnl_pct"].apply(
            lambda x: f"{'+'if(x or 0)>0 else ''}{x:.2f}%" if x else "—"
        )
    if "fees" in df_display.columns:
        df_display["fees"] = df_display["fees"].apply(lambda x: f"{x:.4f}" if x else "0.0000")

    # Renommer les colonnes
    df_display = df_display.rename(columns={k: v for k, v in columns_to_show.items() if k in df_display.columns})

    st.dataframe(
        df_display,
        use_container_width=True,
        hide_index=True,
    )
